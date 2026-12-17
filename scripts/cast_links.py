"""Recover explicit AGY → Codex delegations in one read-only office snapshot."""
from collections import defaultdict
from datetime import datetime, timezone
import json
import ntpath
import re
import shlex


UUID = r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"
CAST_ID = re.compile(rf"\[会话 ID[：:]codex:({UUID})\]")
USER_TASK = """
    SELECT trim(content, char(9,10,13,32)) = ? FROM messages
    WHERE session_id=? AND role='user' AND is_system=0
      AND has_tool_use=0 AND has_thinking=0 AND is_sidechain=0 AND is_compact_boundary=0
    ORDER BY ordinal ASC LIMIT 1
"""


def _seconds(value):
    try:
        value = re.sub(r"(?<=\d)\.\d+", "", value, count=1).replace("Z", "+00:00")
        stamp = datetime.fromisoformat(value)
        return (stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)).timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _after(tokens, symbol):
    if tokens.count(symbol) == 1 and tokens.index(symbol)+1 < len(tokens):
        return tokens[tokens.index(symbol)+1]
    return ""


def _invocation(command):
    """Recognize simple shell invocations, without executing anything or expanding paths."""
    inputs, calls = {}, []
    if re.match(r"^(?:/bin/)?(?:bash|sh) -l?c ", command):
        try:
            wrapper = shlex.split(command)
        except ValueError:
            return None
        if len(wrapper) != 3:
            return None
        command = wrapper[-1]
    lines = iter(command.replace("\\\n", " ").splitlines())
    for line in lines:
        lexer = shlex.shlex(line, posix=True, punctuation_chars="|&;<>")
        lexer.whitespace_split = True
        try:
            parts = list(lexer)
        except ValueError:
            return None
        if not parts:
            continue
        if len(parts) > 3 and parts[0] == "cd" and parts[2] == "&&":
            parts = parts[3:]
        body = ""
        if "<<" in parts:
            end = _after(parts, "<<")
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", end):
                return None
            block = []
            for content in lines:
                if content == end:
                    break
                block.append(content)
            else:
                return None
            body = "\n".join(block)
            if parts[0] == "cat" and (target := _after(parts, ">")):
                inputs[target] = body
        # These are recorded commands, which can use either path separator.
        binary = ntpath.basename(parts[0]).removesuffix(".exe")
        if (binary in ("python", "python3", "py") and len(parts) >= 4
                and ntpath.basename(parts[1]) == "cast.py" and parts[2] == "run"
                and re.fullmatch(r"[a-zA-Z0-9_-]{1,52}", parts[3])
                and _after(parts, "--to") in ("", "codex") and "--resume" not in parts):
            calls.append(("agent-cast", parts[3], ""))
        elif (binary in ("codex", "$CODEX", "$"+"{CODEX}") and parts[1:2] == ["exec"]
              and "resume" not in parts[2:]):
            task = inputs.get(_after(parts, "<"), body)
            calls.append(("codex exec", "", task.strip(" \t\r\n")))
    return calls[0] if len(calls) == 1 else None


def _cast_id(result):
    lines = result.strip().splitlines()
    markers = [(i, match[1]) for i, line in enumerate(lines)
               if (match := CAST_ID.fullmatch(line.strip()))]
    if len(markers) == 1 and markers[0][0] >= len(lines)-2:
        return "codex:" + markers[0][1]
    return None


def _direct_id(db, task, nearby):
    # Compare the complete, distinctive stdin block inside SQLite. Never open
    # any log or other filesystem path supplied by a transcript.
    if len(task) < 160 or len(set(task)) < 16:
        return None
    matches = [key for key in nearby if (hit := db.execute(USER_TASK, (task, key)).fetchone()) and hit[0]]
    return matches[0] if len(matches) == 1 else None


def link_cast(db, sessions):
    """Attach only unambiguous cross-client children. No writes or persistent cache."""
    if not any(column[1] == "session_kind" for column in db.execute("PRAGMA table_info(sessions)")):
        return
    children = {}
    for (key,) in db.execute("SELECT id FROM sessions WHERE agent='codex' AND session_kind='non-interactive'"):
        row = sessions.get(key)
        if (row and row.get("agent") == "codex" and row.get("relationship_type") in (None, "", "subagent")
                and not row.get("is_automated") and row.get("model") != "codex-auto-review"
                and row.get("parent_session_id") not in sessions and re.fullmatch("codex:" + UUID, key)):
            start = _seconds(row.get("started_at"))
            if start is not None:
                children[key] = start
    if not children:
        return
    links = defaultdict(set)
    # Drive the join from the small AGY session set so SQLite can use the agent
    # and session indexes instead of scanning every historical Codex tool call.
    for owner, at, raw, result in db.execute("""
        SELECT t.session_id, m.timestamp, t.input_json, substr(t.result_content,1,65536)
        FROM sessions s CROSS JOIN tool_calls t ON t.session_id=s.id
        CROSS JOIN messages m ON t.message_id=m.id AND t.session_id=m.session_id
        WHERE s.agent IN ('antigravity','antigravity-cli') AND t.tool_name='run_command'
          AND m.role='assistant' AND m.is_system=0 AND length(t.input_json)<=98304
          AND (t.input_json LIKE '%cast.py%' OR t.input_json LIKE '%codex%exec%')
    """):
        if sessions.get(owner, {}).get("agent") not in ("antigravity", "antigravity-cli"):
            continue
        at = _seconds(at)
        if at is None:
            continue
        # AGY timestamps may precede actual execution by tens of seconds.
        nearby = {key for key, start in children.items() if -3 <= start-at <= 240}
        if not nearby:
            continue
        try:
            args = json.loads(raw)
        except (TypeError, ValueError, RecursionError):
            continue
        line = args.get("CommandLine") if isinstance(args, dict) else None
        call = _invocation(line) if isinstance(line, str) else None
        if not call:
            continue
        kind, source, task = call
        if kind == "agent-cast":
            key = _cast_id(result if isinstance(result, str) else "")
        else:
            key = _direct_id(db, task, nearby)
        if key in nearby:
            review = re.search("review|审阅|审查|复核", source if kind == "agent-cast" else task, re.I)
            links[key].add((owner, kind, "委派审阅" if review else "委派任务"))
    for key, matches in links.items():
        if len(matches) == 1:
            owner, kind, role = matches.pop()
            sessions[key].update(parent_session_id=owner, relationship_type="subagent",
                                 delegation=kind, role=role)
