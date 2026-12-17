"""Conservative, snapshot-only alerts. No transcript, command or result text is returned."""
from datetime import datetime, timezone
import re
import sqlite3


ERROR_COUNT = 3
ERROR_WINDOW = 300
CODEX_SILENCE = 300
AGY_SILENCE = 600
CODEX_EXPIRY = 600
AGY_EXPIRY = 1800

# Exclude control flow, waiting, messaging, shell wrappers and queries. An absent
# result for these calls is common even in completely healthy conversations.
FILE_TOOLS = {"edit_file", "write_file", "read_file", "apply_patch", "create_file"}
COMMAND_TOOLS = {"run_command", "exec_command"}
TOOLS = FILE_TOOLS | COMMAND_TOOLS | {"generate_image", "build", "run_tests"}
ENDED = {"clean", "awaiting_user", "aborted", "interrupted", "truncated", "cancelled", "completed"}

# SQLite only emits a boolean for command eligibility. Missing or opaque input
# cannot be distinguished from searches with no matches, so decline those too.
_PROBES = (
    "grep ", "egrep ", "fgrep ", "rg ", "ag ", "find ", "test -", "[ ", "diff ", "ls ", "stat ", "which ",
    "command -v ", "git diff", "git status", "git show", "git log", "git ls-", "pgrep ",
    "ps ", "tail ", "head ", "sleep ", "wait", "watch ", "timeout ", "read ", "poll ",
    "until ", "while ", "curl ", "wget ", "exit 0", "jq ", "awk ", "sed ",
)
_NO_PROBE = " AND ".join("instr(words, ' ' || ?) = 0" for _ in _PROBES)
_QUERY = """
    WITH recent AS (
      SELECT id, session_id, message_id, tool_name, observed_outcome, result_content_length,
             CASE WHEN tool_name IN ('run_command', 'exec_command') AND json_valid(input_json)
                  THEN lower(trim(coalesce(json_extract(input_json,'$.CommandLine'),
                                           json_extract(input_json,'$.cmd')))) END AS command
      FROM tool_calls WHERE session_id=? ORDER BY id DESC LIMIT 3
    ), normal AS (
      SELECT *, ' ' || replace(replace(replace(replace(replace(replace(replace(
        command, char(9),' '),char(10),' '),'|',' '),';',' '),'/',' '),'(',' '),'&',' ') || ' ' AS words
      FROM recent
    )
    SELECT m.ordinal, m.timestamp, t.tool_name, t.observed_outcome, t.result_content_length,
           CASE WHEN length(command)>0 AND instr(command,'||')=0 AND """ + _NO_PROBE + """ THEN 1 ELSE 0 END,
           (SELECT max(x.ordinal) FROM messages x WHERE x.session_id=t.session_id),
           EXISTS (SELECT 1 FROM messages x WHERE x.session_id=t.session_id AND x.ordinal>m.ordinal
                     AND x.role='user' AND x.is_system=0)
    FROM normal t JOIN messages m ON m.id=t.message_id AND m.session_id=t.session_id
    WHERE m.role='assistant' AND m.is_system=0 ORDER BY t.id DESC
"""


def _stamp(value):
    if not isinstance(value, str):
        return 0
    try:
        raw = re.sub(r"(?<=\d)\.\d+", "", value, count=1).replace("Z", "+00:00")
        dt = datetime.fromisoformat(raw)
        return int((dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp())
    except (ValueError, OverflowError, OSError):
        return 0


def _ignored(row):
    return (row.get("is_automated") or row.get("model") == "codex-auto-review"
            or row.get("termination_status") in ENDED)


def attach_evidence(db, sessions, now):
    """Annotate eligible local rows in memory. Old schemas simply lack tool evidence."""
    for key, row in sessions.items():
        row.pop("_alert_tools", None)
        if _ignored(row):
            continue
        stamp = _stamp(row.get("ended_at")) or _stamp(row.get("started_at"))
        expiry = CODEX_EXPIRY if row.get("agent") == "codex" else AGY_EXPIRY
        if not stamp or not 0 <= now-stamp < expiry:
            continue
        try:
            records = db.execute(_QUERY, (key, *_PROBES)).fetchall()
        except sqlite3.OperationalError:
            return
        if not records or records[0][0] != records[0][6]:
            continue
        events = []
        for ordinal, at, tool, outcome, size, eligible, _, newer_input in records:
            when = _stamp(at)
            if (tool not in TOOLS or newer_input or not when or not 0 <= now-when < expiry
                    or (tool in COMMAND_TOOLS and not eligible)
                    or (events and (ordinal >= events[-1][0] or when > events[-1][1] or tool != events[-1][2]))):
                break
            events.append((ordinal, when, tool, outcome == "errored",
                           size is None and outcome in (None, "", "unknown")))
        if events:
            row["_alert_tools"] = events


def alert(row, node, now):
    """Choose at most one evidenced alert. A time-based status alone is insufficient."""
    native = row.get("native") or {}
    if (_ignored(row) or node.get("model") == "codex-auto-review" or node.get("question")
            or node.get("finishedAt") or node.get("stopped") or native.get("killed")):
        return None
    status = node.get("status")
    agent = row.get("agent")
    updated = node.get("updatedAt") or 0
    last_input = max(node.get("lastUserAt") or 0, _stamp(native.get("last_user_input_time")))
    if agent in ("antigravity", "antigravity-cli"):
        activity = _stamp(native.get("last_modified_time"))
        if not activity or not 0 <= now-activity < AGY_EXPIRY or activity < last_input:
            return None
        flag = (native.get("status") or "").removeprefix("CASCADE_RUN_STATUS_")
        if flag == "BLOCKED" and status == "blocked":
            return dict(kind="blocked", text="Antigravity 标记为受阻", at=activity)
        if flag != "RUNNING" or status != "working":
            return None
        silence, expiry = AGY_SILENCE, AGY_EXPIRY
    elif agent == "codex":
        if row.get("termination_status") != "tool_call_pending" or status not in ("working", "recent"):
            return None
        silence, expiry = CODEX_SILENCE, CODEX_EXPIRY
    else:
        return None
    events = row.get("_alert_tools")
    if not events or not 0 <= now-updated < expiry:
        return None
    ordinal, when, tool, _, pending = events[0]
    if (when < last_input or ordinal <= row.get("input_ordinal", -1)
            or (row.get("last_ordinal") is not None and row["last_ordinal"] != ordinal)):
        return None
    if (len(events) == ERROR_COUNT and all(e[3] for e in events)
            and events[-1][0] > row.get("input_ordinal", -1) and events[-1][1] >= last_input
            and now-events[-1][1] <= ERROR_WINDOW):
        action = "终端命令" if tool in COMMAND_TOOLS else "文件操作" if tool in FILE_TOOLS else "工具调用"
        return dict(kind="errors", text=f"{action}连续 {ERROR_COUNT} 次报错", at=when)
    # apply_patch often lacks result telemetry even on success. Never use that
    # missing result as a sign of a long-running operation.
    if pending and tool != "apply_patch" and silence <= now-max(updated, when) < expiry:
        at = max(updated, when)
        return dict(kind="stalled", text=f"暂无工具返回记录，已 {(now-at)//60} 分钟无更新", at=int(at))
    return None
