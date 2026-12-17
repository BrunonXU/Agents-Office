"""Rebuild seven Shanghai calendar days from the personal index, without storing dialogue."""
from collections import defaultdict
from datetime import datetime, timezone
import sqlite3

DAY = 86400
OFFSET = 28800


def midnight(stamp):
    return (stamp + OFFSET) // DAY * DAY - OFFSET


def activity_days(db, sessions, now, epoch):
    """Record per-day last activity and previous turns followed by a new human message."""
    start = midnight(now) - 6 * DAY
    # Restrict reads to recently changed sessions. The queries return metadata only.
    since = datetime.fromtimestamp(start-86400, timezone.utc).date().isoformat()
    for row in sessions.values():
        if (row.get("is_automated") or row.get("model")=="codex-auto-review" or
                max(epoch(row.get("ended_at")),epoch(row.get("started_at"))) < start):
            continue
        try:
            events = db.execute("""
                SELECT cast(strftime('%s', substr(timestamp,1,19)||'Z') AS INTEGER) AS sec
                FROM messages WHERE session_id=? AND timestamp>=?
                AND timestamp GLOB '????-??-??T??:*Z' AND is_system=0
                AND role IN ('assistant','user') AND is_sidechain=0 AND is_compact_boundary=0
            """, (row["id"],since))
            days={}
            for (sec,) in events:
                if sec and start <= sec <= now:
                    day=midnight(sec)
                    days[day]=max(days.get(day,0),sec)
            row["day_activity"]=list(days.values())
            if row.get("parent_session_id") or row.get("relationship_type"):
                continue
            # Don't count progress chatter, tool output, the current unfinished turn or a
            # synthetic user event. The current terminal reply uses turn_fields separately.
            ended=db.execute("""
                SELECT p.timestamp,u.timestamp FROM messages u JOIN messages p
                  ON p.session_id=u.session_id AND p.ordinal=u.ordinal-1
                WHERE u.session_id=? AND u.timestamp>=? AND u.role='user'
                  AND u.is_system=0 AND u.is_sidechain=0 AND u.is_compact_boundary=0
                  AND u.has_tool_use=0 AND u.has_thinking=0 AND u.content_length>0
                  AND coalesce(u.prompt_source,'') IN ('','user','human','interactive','typed')
                  AND coalesce(u.source_type,'') IN ('','message','user_input','user_message','user_prompt')
                  AND coalesce(u.source_subtype,'') IN ('','user_input','user_message','user_prompt')
                  AND p.role='assistant' AND p.is_system=0 AND p.is_sidechain=0
                  AND p.is_compact_boundary=0 AND p.has_tool_use=0
                  AND lower(coalesce(p.source_type,'')) IN ('','message','assistant','planner_response')
                  AND coalesce(p.source_subtype,'') IN ('','completed','final_answer')
                  AND ((p.dialogue_is_content=1 AND p.has_thinking=0) OR length(p.dialogue_text)>0)
                  AND coalesce(p.model,'')!='codex-auto-review'
            """,(row["id"],since))
            row["prior_replies"]=[epoch(t) for t,u in ended if start<=epoch(t)<=epoch(u)<=now]
        except sqlite3.OperationalError:
            # Older indexes still have the current snapshot timestamps.
            continue


def ledger(nodes, rows, now, hidden=()):
    start=midnight(now)-6*DAY
    result={}
    families=defaultdict(list)
    for key,n in nodes.items():
        if n["model"]=="codex-auto-review" or n["role"] in ("自动审阅","独立审阅") or rows[key].get("is_automated"):
            continue
        root=n
        while root["parentId"]:
            root=nodes[root["parentId"]]
        if root["id"] in hidden or root.get("orphan") or root["model"]=="codex-auto-review" or rows[root["id"]].get("is_automated"):
            continue
        families[root["id"]].append(n)

    for key,members in families.items():
        root=nodes[key]
        def record(t):
            if not t or not start<=t<=now:
                return None
            days=result.setdefault(key,{"id":key,"name":root["name"],"agent":root["agent"],"days":{}})["days"]
            day=days.setdefault(midnight(t),{"at":0,"reply":0,"subs":[],"casts":[]})
            day["at"]=max(day["at"],t)
            return day
        for n in members:
            for t in rows[n["id"]].get("day_activity",[]):
                record(t)
            record(n["updatedAt"])
            item=record(n["startedAt"])
            if item and n is not root and rows[n["id"]].get("relationship_type") not in ("fork","continuation"):
                item["subs"].append(n["startedAt"])
                if n.get("delegation") and root["agent"]!="codex" and n["agent"]=="codex":
                    item["casts"].append(n["startedAt"])
        current_reply=root.get("finishedAt") if rows[key].get("final_reply") else None
        for stamp in rows[key].get("prior_replies",[])+[current_reply,(root.get("question") or {}).get("at")]:
            item=record(stamp)
            if item:
                item["reply"]=max(item["reply"],stamp)
        finish=root.get("finishedAt")
        if finish and not any(n["status"] in ("working","blocked") or (n is not root and n["status"] in ("waiting","recent")) or n.get("alert") or n.get("question") for n in members):
            last=max([finish]+[n["updatedAt"] for n in members if n is not root and n["status"]=="done"])
            item=record(last)
            if item: item["ended"]=last
    return list(result.values())
