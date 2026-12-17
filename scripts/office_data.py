"""Build one local, read-only snapshot for the office view (Python 3.10+)."""
from collections import defaultdict
from contextlib import closing, contextmanager, ExitStack
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path, PureWindowsPath
import re
import sqlite3
import office_alerts
import office_ledger
import stat
import time
import unicodedata

AGY = ("antigravity", "antigravity-cli")
UID = r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}"
SESSION = re.compile(rf"(?:codex:{UID}(?:_{UID})?|antigravity(?:-cli)?:{UID})")
CHILD = re.compile(rf'"(?:conversation_id|conversationId)"\s*:\s*"({UID})"')
PRIVATE = re.compile(
    r"(?i)(?:https?://|www\.|\S+@\S+|[\\/`$|;&<>{}]|--\w|"
    r"\b(?:bearer|authorization|cookie|password|passwd|credentials?|sudo|ssh|curl|wget|"
    r"bash|zsh|python3?|node|systemctl|env|git|npm|pip|docker|export|cat|eval|"
    r"echo|printf|rm|chmod|chown|powershell|scp|rsync|base64)\s+|"
    r"(?:token|secret|api[ _-]?key|access[ _-]?key|private[ _-]?key|密码|密钥|口令|令牌|凭证|"
    r"sk-|gh[pousr]_|github_pat_|AKIA|-----BEGIN|passw(?:or)?d|bearer|authorization|cookie)|"
    r"\b\w+\s*=|(?:\d{1,3}\.){3}\d{1,3}|\d{9,}|[a-z\d_+.-]{23,})"
)
ACTIONS = {
    "read_file": "查阅文件", "write_file": "写入文件", "edit_file": "编辑文件",
    "apply_patch": "修改文件", "search_web": "检索资料", "wait": "等待工具响应",
    "swarm": "协调分工", "swarm_wait": "等待团队结果", "spawn_agent": "分配子任务",
    "invoke_subagent": "分配子任务", "followup_task": "更新子任务", "wait_agent": "等待子任务",
    "send_message": "沟通分工", "list_agents": "检查团队状态", "manage_task": "检查任务状态",
    "update_plan": "更新计划", "update_steps": "更新步骤", "update_focus": "更新目标",
    "read_board": "查看协作记录", "post_message": "更新协作记录", "schedule": "安排任务",
    "request_user_input_async": "征询用户意见", "send_message_to_user_async": "汇报进展",
    "interrupt_agent": "中断子任务", "write_stdin": "跟进终端操作",
}
CATEGORIES = {"Read": "查阅文件", "Edit": "修改文件", "Write": "写入文件",
              "Bash": "执行终端操作", "Task": "协调任务", "Search": "检索资料"}


def label(value, limit=42):
    """Only render bounded, harmless labels. Reject sensitive fields as a whole."""
    if not isinstance(value, str) or not value or len(value) > 320:
        return ""
    # Permit ordinary prose such as "Design & review" and "UI/UX" in task titles.
    prose = value.replace(" & ", " and ")
    if "/" in prose:
        prose = re.sub(r"\b([A-Z0-9]{1,6})/(?=[A-Z0-9]{1,6}\b)", r"\1、", prose)
    if PRIVATE.search(prose):
        return ""
    if not value.isprintable() and any(unicodedata.category(c).startswith("C") for c in value):
        return ""
    value = " ".join(value.split()).strip(" #*")
    return value[:limit] + ("…" if len(value) > limit else "")


# Action labels use fixed categories, separate from the main conversation preview.
def _rule(text, literals, commands="", suffix=r"\b"):
    """Most hints are literals. Only check boundaries after finding a command name."""
    names = tuple(commands.split("|")) if commands else ()
    pattern = re.compile(r"\b(?:" + commands + ")" + suffix, re.I) if names else None
    return text, tuple(literals.split("|")), names, pattern


INTENTS = [
    _rule("验证浏览器界面", "playwright|puppeteer|chromium|浏览器验证|页面验收|截图"),
    _rule("执行自动化测试", "pytest|unittest|npm test|npm run test|回归测试|自动化测试"),
    _rule("检查后台服务", "systemctl|systemd|服务状态|重启服务"),
    _rule("修改文件", "apply_patch|write_file|修改文件|写入文件"),
    _rule("分析会话数据", "sqlite|会话索引|数据表|数据库|归档记录"),
    _rule("查阅 GitHub 仓库", "github|拉取请求|代码仓库"),
    _rule("查阅公开资料", "web__|联网|搜索资料|官方文档"),
    _rule("查看图片", "view_image|view_screenshot|检查图片"),
    _rule("检查代码变更", "git status|git log|git diff|git show|工作树|改动范围"),
    _rule("检查接口响应", "接口验证|接口测试", "curl|requests|urllib|fetch"),
    _rule("检查代码语法", "--check", "py_compile|tsc|eslint|pylint|ruff"),
    _rule("同步文件", "同步文件", "rsync|scp"),
    _rule("构建项目", "编译", "build|make|cmake|cargo|ninja"),
    _rule("检查运行环境", "进程状态", "ps|top|pgrep|ss|nvidia-smi", r"\s"),
    _rule("检索项目文件", "搜索代码|定位代码", "rg|grep|find", r"\s"),
    _rule("检查文件目录", "目录结构", "ls|du|pwd|stat"),
    _rule("查阅项目文件", "read_file|查阅文件", "cat|sed|head|tail", r"\s"),
    _rule("检查页面布局", "界面|页面|布局|动画", "html|css|svg|canvas"),
    _rule("运行项目脚本", "运行脚本", "python|python3|node"),
    _rule("检查执行结果", "write_stdin|等待任务"),
    _rule("运行终端任务", "exec_command|终端"),
    _rule("查询工具信息", "tools.|all_tools"),
]


def intent(raw):
    raw = str(raw or "")
    if not raw:
        return ""
    # Python re.I also matches these Unicode variants of ASCII letters.
    text = raw.replace("İ", "i").replace("ı", "i").replace("ſ", "s").lower()
    for action_text, words, names, pattern in INTENTS:
        for word in words:
            if word in text:
                return action_text
        for name in names:
            if name in text:
                if pattern.search(raw):
                    return action_text
                break
    return ""


def action(name, category, snippet):
    if name in ("apply_patch", "edit_file", "write_file", "read_file"):
        prefix = "查阅" if name == "read_file" else "修改"
        source = str(snippet or "").split("\n", 2)
        header = " ".join(source[:2])[:350]
        for pattern, kind in [
            (r"(?:test_|\.test\.|\.spec\.)", "测试文件"),
            (r"\.css\b", "界面样式"), (r"\.html\b", "页面结构"),
            (r"\.(?:ts|tsx|jsx|js|svelte)\b", "应用脚本"),
            (r"\.py\b", "Python 模块"), (r"\.go\b", "Go 模块"),
            (r"\.(?:toml|ya?ml|service|ini)\b", "配置文件"),
            (r"\.md\b", "项目文档"),
        ]:
            if re.search(pattern, header, re.I):
                return prefix + kind
    if name in ("exec", "run_command", "exec_command"):
        return intent(snippet) or "处理项目数据"
    return ACTIONS.get(name, CATEGORIES.get(category, "调用工具"))


def epoch(raw):
    if not isinstance(raw, str) or len(raw) < 19:
        return 0
    # Python 3.10 does not accept the nanosecond precision used by both databases.
    try:
        if raw[19:20] == "." and raw.endswith("Z") and raw[20:-1].isdecimal():
            text = raw[:19] + "+00:00"
        else:
            text = re.sub(r"(?<=\d)\.\d+", "", raw, count=1).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        return int((dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp())
    except (ValueError, OverflowError, OSError):
        return 0


def event_time(raw):
    """Compare events within the same second, including SQLite's nanosecond suffixes."""
    stamp = epoch(raw)
    if stamp <= 0:
        return 0
    fraction = re.match(r".{19}\.(\d{1,9})", raw)
    return stamp + (float("0." + fraction[1]) if fraction else 0)


def _uid():
    """Use POSIX ownership where available. Windows uses the current account's ACLs."""
    getuid = getattr(os, "getuid", None)
    if getuid is None:
        return None
    uid = getuid()
    if os.geteuid() != uid:
        raise PermissionError()
    return uid


def _absolute(path):
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Expected an absolute local path without parent traversal")
    if isinstance(path, PureWindowsPath):
        if (not re.fullmatch(r"[a-zA-Z]:", path.drive)
                or any(":" in part or part.endswith((" ", ".")) for part in path.parts[1:])):
            raise ValueError("Device paths, shares and alternate streams are not supported")
    return path


def _linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _checked(path, *, directory=False):
    """Reject symlinks, directory junctions, reparse points and nonregular files."""
    _absolute(path)
    if os.name == "nt":
        # Check each parent before resolving the next component. In particular,
        # do not follow a junction to a remote share while resolving a path.
        for parent in reversed(path.parents):
            if _linked(parent.lstat()):
                raise PermissionError()
    info = path.lstat()
    uid = _uid()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if (_linked(info) or not expected(info.st_mode) or (uid is not None and info.st_uid != uid)
            or (not directory and info.st_nlink > 1) or path.resolve(strict=True) != path):
        raise PermissionError()
    return info


def read(path, load):
    """Use a read-only transaction including any live WAL."""
    path = Path(path)
    _checked(path.parent, directory=True)
    _checked(path)
    for suffix in ("-wal", "-shm", "-journal"):
        entry = Path(str(path) + suffix)
        try:
            entry.lstat()
        except FileNotFoundError:
            continue
        _checked(entry)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("BEGIN")
        return load(db)


def native(db):
    columns = {r["name"] for r in db.execute("PRAGMA table_info(conversation_summaries)")}
    user_time = "last_user_input_time" if "last_user_input_time" in columns else "NULL"
    return [dict(r) for r in db.execute(f"""
        SELECT conversation_id, parent_conversation_id, substr(agent_name,1,80) agent_name,
               substr(title,1,160) title, status, killed, not_fully_idle, last_modified_time,
               {user_time} AS last_user_input_time
        FROM conversation_summaries ORDER BY last_modified_time DESC
    """) if isinstance(r["conversation_id"], str) and re.fullmatch(UID, r["conversation_id"])]


def plan(data):
    raw = data.get("steps") or data.get("plan")
    if not isinstance(raw, list) or len(raw) > 50:
        return None
    states = {"completed": "done", "done": "done", "pending": "waiting", "in_progress": "working"}
    steps = []
    for item in raw:
        if not isinstance(item, dict):
            return None
        status = item.get("status")
        if status == "skipped":
            continue
        if not isinstance(status, str) or status not in states:
            return None
        text = label(item.get("step") or item.get("title"), 52) or "步骤 " + str(len(steps)+1)
        steps.append(dict(text=text, status=states[status]))
    if steps:
        return dict(steps=steps, total=len(steps), done=sum(s["status"] == "done" for s in steps))


def local_file(path, roots):
    """Only include owned, regular transcript sources from the configured local roots."""
    try:
        if not path or not isinstance(path, (str, Path)):
            return False
        path = Path(path)
        if not any(path.is_relative_to(root) for root in roots):
            return False
        _checked(path)
        return True
    except (ValueError, RuntimeError, OSError):
        return False


@contextmanager
def source_checks(roots):
    """Pin shared directories only during this snapshot. Check each file separately."""
    uid = _uid()
    if (uid is None or not hasattr(os, "O_PATH") or os.open not in os.supports_dir_fd
            or os.stat not in os.supports_dir_fd):
        yield lambda agent, path: local_file(path, roots[agent])
        return
    prefixes = {a: tuple(str(r)+"/" for r in paths) for a, paths in roots.items()}
    with ExitStack() as stack:
        directories = {}

        def directory(name):
            if name not in directories:
                parent, _, part = name.rpartition("/")
                base = directory(parent) if part else None
                # O_DIRECTORY rejects O_PATH symlink handles even with O_NOFOLLOW.
                fd = os.open(part or "/", os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=base)
                stack.callback(os.close, fd)
                directories[name] = fd
            return directories[name]

        def check(agent, path):
            if not isinstance(path, str) or not path.startswith(prefixes[agent]):
                return local_file(path, roots[agent])
            parent, _, name = path.rpartition("/")
            if ("/../" in path or "/./" in path or "//" in path or not name
                    or path.count("/") > 64 or (len(directories) >= 128 and parent not in directories)):
                return local_file(path, roots[agent])
            try:
                meta = os.stat(name, dir_fd=directory(parent), follow_symlinks=False)
                return meta.st_uid == uid and meta.st_nlink == 1 and stat.S_ISREG(meta.st_mode)
            except OSError as error:
                if error.errno in (errno.EMFILE, errno.ENFILE):
                    return local_file(path, roots[agent])
                return False
            except ValueError:
                return False

        yield check


def read_input_times(db, sessions, now):
    """Inspect metadata only. Avoid treating a tool response or worker notification as input."""
    query = """
        SELECT m.timestamp, m.ordinal,
               (SELECT max(last.ordinal) FROM messages last WHERE last.session_id=m.session_id) AS last_ordinal
        FROM messages m
        WHERE m.session_id=? AND m.role='user' AND m.is_system=0
          AND m.has_tool_use=0 AND m.has_thinking=0
          AND m.content_length>0 AND m.is_compact_boundary=0 AND m.is_sidechain=0
          AND lower(coalesce(m.source_subtype,'')) IN ('','user_input','user_message','user_prompt')
          AND lower(coalesce(m.source_type,'')) IN ('','user_input','user_message','user_prompt','message')
          AND lower(coalesce(m.prompt_source,'')) IN ('','user','human','interactive','typed')
        ORDER BY m.ordinal DESC LIMIT 1
    """
    for s in sessions.values():
        # Generic "user" messages of subordinate sessions may be delegated by the parent.
        if s["is_automated"] or s["relationship_type"] == "subagent" or s["model"] == "codex-auto-review":
            continue
        latest = db.execute(query, (s["id"],)).fetchone()
        timestamp = event_time(latest[0]) if latest else 0
        if latest:
            s["input_ordinal"] = latest["ordinal"]
            s["last_ordinal"] = latest["last_ordinal"]
        if 0 < timestamp <= now + 60:
            s["input_time"] = timestamp


INTERNAL = re.compile(
    r"(?i)(?:<(?:/?think|/?analysis|/?system|/?developer|/?assistant|/?tool|/?agent|/?subagent|/?instruction)"
    r"|\[(?:/?thinking|analysis|tool|system|developer|internal|subagent|reasoning|checkpoint)"
    r"|message type:|NEW_TASK|\b(?:system|developer|internal|user) (?:prompt|message|instructions?)\b"
    r"|chain.of.thought|assistant to=|AGENTS[.]md instructions|you are (?:chatgpt|codex|an? (?:ai|agent))"
    r"|(?:^|\n)\s*(?:system|developer|analysis|"
    r"reasoning|assistant|human|user|tool(?:_result)?|payload|用户|系统提示|内部指令|思考过程)\s*[:：]"
    r"|\b(?:tool_calls?|function_call|tool_result|mcp__|functions\.|tools\.)|"
    r"\b(?:BEGIN|END)[ _-]+(?:PRIVATE|SSH|OPENSSH|RSA)|(?:验证码|助记词|口令|密钥|密码|令牌|凭据|私钥))")
COMMAND = re.compile(
    r"(?i)(?:^(?:[>$]|[+#-]{3}|\w+@\S+[:$]|(?:ls|cd|ps|make|rm|df|du|find|sed|grep|rg|awk|tail|head|"
    r"mkdir|touch|mv|cp|sh|ssh|env|source|apt|uv|npx|pnpm|yarn|sudo|wget|kubectl|chmod|kill|set)\s)"
    r"|^(?:import |from \S+ import |package |use \w+::|#include )"
    r"|\b(?:class|def|const|function|var|let)\s+\w+\s*(?:=|\(|:|import\b)|"
    r"\b(?:select|insert|delete|update)\s+.*?\b(?:from|into|set)\b|[{}<>]|\w+\([^)]*\))")
LINK = re.compile(r"!?\[([^\]\n]{0,128})\]\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)")
ADDRESS = re.compile(
    r"(?i)(?:(?:[a-z][a-z0-9+.-]*://|www\.|mailto:|[a-z]:[\\/]|\b[\w.+-]+@|"
    r"\b(?:[a-z0-9-]+\.)+(?:io|org|net|com|cn|dev|ai|app|edu|gov)\b|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"(?<!\d)(?:~|\.{1,2}|[a-z0-9_.-]+)?[\\/])[^\s，、；。！？（）【】\]<>]*"
    r"|\b[\w.-]+\.(?:py|sh|go|rs|html|js|jsx|ts|tsx|css|json|md|toml|ya?ml|log|env|pem|txt|db)\b)")


def preview_text(raw, limit=90):
    """Plain text only. If the newest message cannot be safely excerpted, do not backtrack."""
    if not isinstance(raw, str):
        return ""
    raw = unicodedata.normalize("NFC", raw[:768]).replace("\r\n", "\n")
    if INTERNAL.search(raw) or any(unicodedata.category(c).startswith("C") for c in raw if c not in "\n\t"):
        return ""
    # Do not cut into a fenced block or include shell snippets hidden in a link.
    prose = re.split(r"```|~~~|<!--", raw, maxsplit=1)[0]
    prose = LINK.sub(r"\1", prose)
    prose = re.sub(r"`{1,2}[^`\n]*`{1,2}", "…", prose)
    prose = ADDRESS.sub("…", prose)
    parts = []
    for line in prose.splitlines():
        line = re.sub(r"^(?:#{1,6}|[-*+]\s*(?:\[[xX ]\])?|\d{1,3}[.)、])\s+", "", line.strip())
        line = re.sub(r"\*+|__|~~|\[\d+\]", "", line).strip()
        line = re.sub(r"(?:…\s*){2,}", "…", line)
        if not line:
            continue
        # Allow short names with a connecting ampersand, never a shell separator.
        checked = re.sub(r"\b([A-Za-z]{1,10})&([A-Za-z]{1,10})\b", r"\1 \2", line).replace(" & ", "   ")
        # Keep only a substantial prose prefix before a technical command.
        hazard = PRIVATE.search(checked)
        trimmed = bool(hazard and hazard[0].endswith(" ") and hazard.start() >= 12)
        if trimmed:
            line = line[:hazard.start()].rstrip() + "…"
            checked = checked[:hazard.start()]
        if COMMAND.search(line) or PRIVATE.search(checked) or re.search(r"[\[\]`]|\b[0-9a-fA-F]{12,}\b", line):
            break
        parts.append(" ".join(line.split()))
        if trimmed or sum(map(len, parts)) >= limit:
            break
    result = " ".join(parts).strip()
    if len(re.findall(r"[^\W\d_]", result[:limit])) < 2:
        return ""
    return result if len(result) <= limit else result[:limit-1].rstrip(" …") + "…"


DECISION = re.compile(
    r"(?i)^(?:(?:请(?:你|您)?|需要(?:你|您)|等待(?:你|您)|还需(?:你|您))"
    r"(?:确认(?:一下)?(?:是否|要不要|能否|采用|允许|授权|继续|执行|删除|发布|部署)|"
    r"选择|决定|批准|授权|明确(?:是否|选择))"
    r"|(?:你|您)(?:希望|想要|决定|倾向|打算|选择).{0,42}(?:还是|哪种|哪个|哪一)"
    r"|是否(?:同意|授权|允许|批准)(?:我|继续|执行|删除|发布|部署)"
    r"|(?:please |(?:i |we )?need you to )(?:confirm (?:whether|if)|choose|decide|approve|authorize)\b"
    r"|(?:do you (?:approve|authorize)|which .{1,32} should (?:i|we) (?:use|choose|deploy))\b)"
)


def decision_text(body):
    """Only a direct, final decision request. A question mark alone proves nothing."""
    if len(body) > 768 or INTERNAL.search(body) or re.search(r"\x60{3}|~~~|<!--", body):
        return ""
    tail = re.split(r"[\n。！？!?]\s*(?=\S)", body.strip())[-1]
    text = preview_text(tail)
    if (not text or "…" in text or not DECISION.match(text)
            or re.search(r"如果|若有|如需|可选|有需要|if you|optionally", text, re.I)):
        return ""
    return text


def read_replies(db, sessions, now):
    """Read only the last public assistant projection or the first visible question."""
    # In 0.52 dialogue_is_content marks a deduplicated copy. Unmarked raw content
    # can include tool renderings and thinking, so never use it as a fallback.
    # Codex's async picker immediately returns {"accepted":true}. AgentsView
    # 0.52 may retain only that acknowledgement's byte length. The actual
    # answer arrives as a new user message and moves :boundary past the picker.
    query = """
        WITH latest AS (
          SELECT m.ordinal, m.timestamp, m.model, m.source_subtype, t.tool_name,
            (coalesce(t.result_content_length,0)=0 AND coalesce(t.result_content,'')=''
             AND coalesce(t.observed_outcome,'') IN ('','unknown')
             OR (t.tool_name='request_user_input_async' AND (
               t.result_content='{"accepted":true}' OR
               (coalesce(t.result_content,'')='' AND t.observed_outcome='content'
                AND t.result_content_length=length('{"accepted":true}'))))) AS unresolved,
            substr(CASE
            WHEN t.tool_name IN ('ask_question','request_user_input','request_user_input_async') THEN
              CASE WHEN json_valid(t.input_json) THEN
                CASE WHEN t.tool_name='request_user_input_async'
                     THEN json_extract(t.input_json,'$.questions[0].title')
                     ELSE json_extract(t.input_json,'$.questions[0].question') END END
            WHEN m.dialogue_is_content=1 AND m.has_thinking=0 THEN m.content
            WHEN m.dialogue_is_content=0 THEN m.dialogue_text
          END,1,769) AS body
          FROM messages m LEFT JOIN tool_calls t ON t.message_id=m.id AND t.session_id=m.session_id
          WHERE m.session_id=:sid AND m.ordinal>:boundary AND m.role='assistant'
            AND m.is_system=0 AND m.is_sidechain=0 AND m.is_compact_boundary=0
            AND lower(coalesce(m.source_type,'')) IN ('','message','assistant','planner_response')
            AND lower(coalesce(m.source_subtype,'')) IN ('','completed','final_answer','commentary')
            AND ((m.has_tool_use=0 AND t.id IS NULL AND
                   ((m.dialogue_is_content=1 AND NOT m.has_thinking) OR length(m.dialogue_text)>0))
              OR t.tool_name IN ('ask_question','request_user_input','request_user_input_async'))
          ORDER BY CASE WHEN :active AND t.tool_name='request_user_input_async' THEN 0 ELSE 1 END,
                   m.ordinal DESC,t.id LIMIT 1
        )
        SELECT timestamp, body, ordinal, source_subtype, tool_name, unresolved FROM latest
        WHERE coalesce(model,'')!='codex-auto-review'
          AND NOT EXISTS (SELECT 1 FROM secret_findings f
                          WHERE f.session_id=:sid AND f.message_ordinal=latest.ordinal)
          AND NOT EXISTS (SELECT 1 FROM messages u WHERE u.session_id=:sid AND u.ordinal=:boundary
                          AND u.role='user' AND (trim(latest.body)=trim(u.content)
                            OR (length(trim(u.content))>=8 AND instr(latest.body,trim(u.content))>0)))
    """
    for s in sessions.values():
        if (s["parent_session_id"] or s["relationship_type"] or s["is_automated"]
                or s["model"] == "codex-auto-review" or "input_time" not in s):
            continue
        try:
            active = s["agent"] == "codex" and s["termination_status"] == "tool_call_pending"
            candidate = db.execute(query, {"sid": s["id"], "boundary": s["input_ordinal"],
                                           "active": active}).fetchone()
        except sqlite3.OperationalError:
            # An older index with no public projections cannot safely supply previews.
            return
        if not candidate:
            continue
        timestamp = event_time(candidate["timestamp"])
        if not s["input_time"] <= timestamp <= now + 60:
            continue
        text = preview_text(candidate["body"])
        if text:
            s["preview"] = text
            s["preview_time"] = timestamp
            last = candidate["ordinal"] == s["last_ordinal"]
            if candidate["tool_name"]:
                if candidate["unresolved"] and (last or (active and candidate["tool_name"] == "request_user_input_async")):
                    s["tool_question"] = text
                    s["question_ordinal"] = candidate["ordinal"]
            elif last and candidate["source_subtype"] != "commentary":
                s["final_reply"] = True
                s["decision"] = decision_text(candidate["body"])


def turn_fields(node, row, now):
    """Report a main session's open decision or completion, never a timeout transition."""
    native = row.get("native", {})
    if native.get("killed") or row.get("termination_status") in ("truncated", "interrupted", "aborted"):
        return
    stamp = node["previewAt"]
    status = node["status"]
    idle = status == "idle" and not native.get("not_fully_idle")
    terminal = idle or (row["agent"] == "codex" and row.get("termination_status") in ("awaiting_user", "clean")
                        and status in ("waiting", "done"))
    question = row.get("tool_question") if status != "unknown" or row.get("termination_status") == "tool_call_pending" else ""
    if terminal:
        question = question or row.get("decision")
    if stamp and question:
        node["question"] = dict(ordinal=row.get("question_ordinal", row["last_ordinal"]), text=question, at=stamp)
    elif terminal and stamp and row.get("final_reply"):
        node["finishedAt"] = stamp
    elif idle and row.get("input_time") and (plan := node["progress"]) and not plan["previous"]:
        # Only a fully completed plan that is itself the last event of this turn.
        if (plan["done"] == plan["total"] and 0 < plan["updatedAt"] <= now+60
                and row["last_ordinal"] == row.get("plan_ordinal") > row["input_ordinal"]):
            node["finishedAt"] = plan["updatedAt"]


def archive(db, now, home, codex_home):
    roots = {a: [home/".gemini"/a/"conversations"] for a in AGY}
    roots["codex"] = [codex_home/folder for folder in ("sessions", "archived_sessions")]
    # Full messages and command outputs stay in SQLite. Never fall back to a prompt as a title.
    query = """
        SELECT id,agent,parent_session_id,relationship_type,started_at,ended_at,file_path,
               termination_status,message_count,is_automated,
               CASE WHEN coalesce(display_name,session_name,'') != coalesce(first_message,'')
                    THEN substr(coalesce(display_name,session_name),1,160) END title,
               (SELECT model FROM messages m WHERE m.session_id=s.id AND model<>''
                ORDER BY ordinal DESC LIMIT 1) AS model
        FROM sessions s WHERE agent IN ('codex','antigravity','antigravity-cli')
           AND deleted_at IS NULL AND source_missing_at IS NULL ORDER BY ended_at DESC
    """
    with source_checks(roots) as check:
        sessions = {r["id"]: dict(r) for r in db.execute(query)
                    if isinstance(r["id"], str) and SESSION.fullmatch(r["id"]) and r["id"].startswith(r["agent"]+":")
                    and check(r["agent"], r["file_path"])}
    db.create_function("tool_label", 3, action)
    db.create_function("progress_label", 1, intent)
    for r in sessions.values():
        r["activity"] = []
        if not r["message_count"]:
            continue
        recent = epoch(r["ended_at"]) > now - 86400
        detailed = recent or r["agent"] in AGY or r["relationship_type"] != "subagent"
        for tool in db.execute("""
            SELECT tool_label(t.tool_name,t.category,CASE WHEN t.tool_name IN
                       ('exec','run_command','exec_command','apply_patch','edit_file','write_file',
                        'read_file') THEN substr(t.input_json,1,1400) END),
                   m.timestamp FROM tool_calls t
            JOIN messages m ON m.id=t.message_id
            WHERE t.session_id=? ORDER BY t.id DESC LIMIT ?
        """, (r["id"], 8 if detailed else 1)):
            r["activity"].append(dict(time=event_time(tool[1]), text=tool[0]))
        if recent and r["agent"] == "codex":
            update = db.execute("""
                SELECT timestamp,progress_label(substr(content,1,240))
                FROM messages WHERE session_id=? AND role='assistant' AND NOT is_system
                  AND NOT has_thinking AND NOT has_tool_use ORDER BY ordinal DESC LIMIT 1
            """, (r["id"],)).fetchone()
            if update and update[1] and epoch(update[0]) >= epoch(r["ended_at"])-600:
                r["activity"].append(dict(time=event_time(update[0]),text="进展 · "+update[1]))
        events = sorted(r["activity"],key=lambda e:e["time"],reverse=True)
        r["activity"] = [e for i,e in enumerate(events) if i == 0 or e["text"] != events[i-1]["text"]][:5]

    # Extract only declared plans, short focus labels, and delegation metadata.
    db.create_function("child_uuid", 1, lambda s: m[1] if (m := CHILD.search(str(s or ""))) else "")
    for r in db.execute("""
        SELECT t.session_id,t.tool_name,substr(t.input_json,1,8192) args,
               CASE WHEN t.tool_name IN ('swarm','invoke_subagent') THEN
                    child_uuid(substr(t.result_content,1,1800)) ELSE t.subagent_session_id END child,
               m.timestamp, m.ordinal
        FROM tool_calls t JOIN messages m ON m.id=t.message_id
        WHERE t.tool_name IN ('update_plan','update_steps','update_focus','swarm','invoke_subagent')
           OR (t.tool_name='spawn_agent' AND t.subagent_session_id<>'')
        ORDER BY m.ordinal DESC, t.id DESC
    """):
        owner = sessions.get(r["session_id"])
        if not owner or not r["args"]:
            continue
        try:
            args = json.loads(r["args"])
        except (ValueError, RecursionError, TypeError):
            continue
        if not isinstance(args, dict):
            continue
        name = r["tool_name"]
        if name in ("update_steps","update_plan"):
            if "progress" not in owner:
                owner["progress"] = plan(args)
                owner["planned_at"] = event_time(r["timestamp"])
                owner["plan_ordinal"] = r["ordinal"]
        elif name == "update_focus":
            if "focus" not in owner and args.get("focus"):
                owner["focus"] = label(args["focus"], 64)
                owner["focused_at"] = event_time(r["timestamp"])
        elif r["child"] and (name != "swarm" or args.get("action") == "add"):
            child_id = r["child"] if name == "spawn_agent" else owner["agent"]+":"+r["child"]
            child = sessions.get(child_id)
            if child and child["parent_session_id"] == owner["id"]:
                role = args.get("Role") or args.get("title") or args.get("task_name")
                if not role and isinstance(args.get("brief"), str):
                    line = args["brief"].split("\n",1)[0].removeprefix("你是")
                    if "swarm's stall monitor" in line:
                        role = "监控团队进度"
                    else:
                        phrase = re.split(r"[，。；（]",line)[0]
                        role = phrase if phrase != args["brief"] else intent(phrase)
                child.setdefault("role", label(role, 32))
    read_input_times(db, sessions, now)
    from cast_links import link_cast
    link_cast(db, sessions)
    read_replies(db, sessions, now)
    office_alerts.attach_evidence(db, sessions, now)
    office_ledger.activity_days(db, sessions, now, epoch)
    return sessions


def task_details(row, now):
    """Keep the last published plan, without borrowing its goal for a later request."""
    asked = row.get("input_time", 0)
    native_time = event_time(row.get("native", {}).get("last_user_input_time"))
    if 0 < native_time <= now + 60:
        asked = max(asked, native_time)
    planned = row.get("planned_at", 0)
    focused = row.get("focused_at", 0)
    progress = row.get("progress")
    current_step = ""
    if progress:
        progress = dict(progress, updatedAt=int(planned), previous=bool(0 < planned < asked))
        if planned >= asked:
            current_step = next((step["text"] for step in progress["steps"]
                                 if step["status"] == "working" and not step["text"].startswith("步骤 ")), "")
    focus = row.get("focus") if focused >= asked else ""
    task = (focus or current_step) if focused >= planned else (current_step or focus)
    if not task:
        # History stays visible on the node, but only activity from the new turn can become its goal.
        activity = [event for event in row["activity"] if event["time"] >= asked]
        if activity:
            task = activity[0]["text"]
            if row["agent"] == "codex" and task in ("处理项目数据","查询工具信息","等待工具响应",
                                                   "沟通分工","更新子任务","运行终端任务"):
                detail = next((x["text"] for x in activity[1:] if x["text"] != task
                               and x["time"] >= activity[0]["time"]-600), "")
                if detail:
                    task += " · "+detail.removeprefix("进展 · ")
        elif asked:
            task = "本轮尚无任务更新"
    return task, progress, int(asked)


def state(row, now):
    stamp = row["updatedAt"]
    age = now - stamp if stamp else float("inf")
    source = row.get("native")
    if source:
        native_time = epoch(source.get("last_modified_time"))
        native_age = now - native_time if native_time else float("inf")
        status = (source["status"] or "").removeprefix("CASCADE_RUN_STATUS_")
        if source["killed"]:
            return "done", "原生标记已终止"
        if status in ("RUNNING","WAITING","BLOCKED"):
            if not -60 <= native_age < 1800:
                return "unknown", "原生状态已过期"
            return {"RUNNING": ("working","原生标记运行中"),
                    "WAITING": ("waiting","原生标记等待"),
                    "BLOCKED": ("blocked","原生标记受阻")}[status]
        if status == "IDLE":
            if source["not_fully_idle"] and -60 <= native_age < 600:
                return "recent", "原生空闲，仍有后台活动标记"
            return "idle", "原生标记空闲"
    if age < -60 or not stamp:
        return "unknown", "无可靠时间"
    if row["agent"] == "codex":
        term = row["termination_status"]
        if term in ("clean","awaiting_user"):
            if term == "awaiting_user" and row["relationship_type"] != "subagent" and age < 600:
                return "waiting", "本轮结束，等待输入"
            return "done", "上轮已结束"
        if term == "truncated":
            return "unknown", "记录不完整"
        if term == "tool_call_pending":
            if age < 90:
                return "working", "近期有未收尾调用，推测运行中"
            if age >= 600:
                return "unknown", "上次调用未收尾，记录已过期"
    if age < 600:
        return "recent", "近期有记录，运行状态未确认"
    return "unknown", "没有实时状态"


def build(home=None, now=None, hidden=(), *, index=None, codex_home=None):
    """Build a snapshot from explicitly selected local sources without creating files."""
    home = _absolute(Path.home() if home is None else Path(home))
    index = _absolute(home/".agentsview"/"sessions.db" if index is None else Path(index))
    codex_home = _absolute(home/".codex" if codex_home is None else Path(codex_home))
    now = int(time.time()) if now is None else now
    warnings = []
    try:
        rows = read(index, lambda db: archive(db, now, home, codex_home))
    except FileNotFoundError:
        rows = {}
    except (OSError, RuntimeError, sqlite3.Error):
        rows = {}
        warnings.append("会话索引暂不可用，缺少 Codex 及分工详情。")
    for agent in AGY:
        root = home/".gemini"/agent
        try:
            summaries = read(root/"conversation_summaries.db", native)
        except FileNotFoundError:
            continue
        except (OSError, RuntimeError, sqlite3.Error):
            warnings.append(("Antigravity CLI" if agent.endswith("-cli") else "Antigravity")
                            + " 原生状态暂不可用。")
            continue
        for n in summaries:
            key = agent + ":" + n["conversation_id"]
            if key not in rows:
                # Ignore copied or stale summary rows pointing to conversations on another device.
                if not local_file(root/"conversations"/(n["conversation_id"]+".db"),[root/"conversations"]):
                    continue
                rows[key] = dict(id=key, agent=agent, parent_session_id=None,
                                 relationship_type="", started_at=None, ended_at=None,
                                 title=n["title"],message_count=1, activity=[])
            row = rows[key]
            row["native"] = n
            if n["parent_conversation_id"] and isinstance(n["parent_conversation_id"], str):
                row["parent_session_id"] = agent+":"+n["parent_conversation_id"]
                row["relationship_type"] = "subagent"

    parents = {r["parent_session_id"] for r in rows.values()}
    nodes = {}
    models = {}
    for key,r in rows.items():
        if not r["message_count"] and key not in parents and not r.get("native"):
            continue
        parent = r["parent_session_id"]
        if parent not in rows or parent == key:
            parent = None
        n = r.get("native", {})
        updated = max(epoch(n.get("last_modified_time")), epoch(r["ended_at"]) or epoch(r["started_at"]))
        r["updatedAt"] = updated
        status, evidence = state(r, now)
        is_child = r["relationship_type"] == "subagent"
        raw_model = r.get("model")
        if raw_model not in models:
            models[raw_model] = label(raw_model, 42)
        model = models[raw_model]
        title = label(n.get("agent_name"), 28) or label(r.get("title"))
        role = r.get("role") or ("自动审阅" if model == "codex-auto-review" else "")
        if is_child and not parent:
            role = "独立审阅" if model == "codex-auto-review" else "独立子任务"
        if not role:
            role = {"subagent": "子任务" if parent else "独立子任务", "fork": "分支会话",
                    "continuation": "延续会话"}.get(r["relationship_type"], "主会话")
        task, progress, last_user = task_details(r, now)
        activity = [dict(event, time=int(event["time"])) for event in r["activity"]]
        nodes[key] = dict(id=key, parentId=parent, agent=r["agent"],
                          name=title or role+" "+key.split(":")[1][:8], role=role,
                          task=task or title or role,
                          status=status, evidence=evidence, updatedAt=updated,
                          startedAt=epoch(r["started_at"]), model=model, progress=progress, activity=activity)
        if n.get("killed"):
            nodes[key]["stopped"] = True
        if parent and r.get("delegation"):
            nodes[key]["delegation"] = r["delegation"]
        if last_user:
            nodes[key]["lastUserAt"] = last_user
        # Re-check lineage and native input after the archive snapshot. AGY can
        # already know about a newly submitted prompt while the index is behind.
        if (not r["parent_session_id"] and not r["relationship_type"] and not r.get("is_automated")
                and model != "codex-auto-review"):
            stamp = r.get("preview_time", 0)
            valid = stamp > 0 and stamp >= event_time(n.get("last_user_input_time"))
            if status in ("working", "recent") and now - stamp >= 600 and not r.get("tool_question"):
                valid = False
            nodes[key]["preview"] = r.get("preview", "") if valid else ""
            nodes[key]["previewAt"] = int(stamp) if valid else 0
            turn_fields(nodes[key], r, now)
        signal = office_alerts.alert(r, nodes[key], now)
        if signal:
            nodes[key]["alert"] = signal
        if is_child and not parent:
            nodes[key]["orphan"] = True
    # Detach malformed cycles without dropping any reachable sessions.
    seen = set()
    for key in nodes:
        chain = set()
        while key and key not in seen:
            if key in chain:
                nodes[key]["parentId"] = None
                break
            chain.add(key)
            key = nodes[key]["parentId"]
        seen.update(chain)
    return dict(generatedAt=now,warnings=warnings,nodes=select_groups(nodes, hidden),
                ledger=office_ledger.ledger(nodes, rows, now, hidden))


def select_groups(nodes, hidden=()):
    """Keep complete families. Always include AGY and active Codex teams, then recent history."""
    ordered = sorted(nodes.values(),key=lambda x:x["updatedAt"],reverse=True)
    groups = defaultdict(list)
    for n in ordered:
        root = n
        while root["parentId"]:
            root = nodes[root["parentId"]]
        groups[root["id"]].append(n)
    # Reserve the latest five visible Codex teams plus one for instant refill.
    # Hidden teams, busy desks and background approvals must not consume these slots.
    reserve = set()
    def last_activity(key):
        return max((x["updatedAt"] for x in groups[key] if x.get("model") != "codex-auto-review"),default=0)
    for key in sorted(groups, key=last_activity, reverse=True):
        node = nodes[key]
        if (key in hidden or node.get("orphan") or node["agent"] != "codex"
                or node.get("model") == "codex-auto-review"):
            continue
        if any(x["status"] == "working" and x.get("model") != "codex-auto-review" for x in groups[key]):
            continue
        reserve.add(key)
        if len(reserve) == 6:
            break
    keep = set()
    budget = 285_000
    teams = 0
    def mandatory(key):
        return key in reserve or any(x.get("alert") or x.get("question") or x["agent"] in AGY or x["status"] in ("working","waiting","recent")
                                     for x in groups[key])
    for key, group in sorted(groups.items(),key=lambda item:not mandatory(item[0])):
        pinned = mandatory(key)
        if not pinned and (teams >= 20 or nodes[key].get("orphan")):
            continue
        size = len(json.dumps(group,ensure_ascii=False,separators=(",",":")).encode())
        if not pinned and size > budget:
            continue
        budget -= size
        keep.update(x["id"] for x in group)
        if nodes[key]["agent"] == "codex" and not nodes[key].get("orphan"):
            teams += 1
    return [n for n in ordered if n["id"] in keep]


def hidden_roots(file):
    """Read only a list of hidden session IDs."""
    try:
        file = Path(file)
        before = _checked(file)
        if before.st_size > 1048576:
            return set()
        with file.open("rb") as source:
            meta = os.fstat(source.fileno())
            if not os.path.samestat(meta, before) or meta.st_size > 1048576:
                return set()
            values = json.loads(source.read(1048577))
            if isinstance(values, list):
                return {v for v in values if isinstance(v, str) and SESSION.fullmatch(v)}
    except (OSError, ValueError, RuntimeError):
        pass
    return set()
