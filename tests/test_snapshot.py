"""Synthetic snapshot fixtures. No accounts, agent binaries or user databases required."""
from contextlib import closing
import json
import os
from pathlib import Path, PureWindowsPath
import sqlite3
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import office_data as snapshot


AT = "2026-01-02T03:04:05.065432100Z"
NOW = snapshot.epoch(AT)

# Minimal subset of the AgentsView 0.52 tables used by the reader.
INDEX = """
CREATE TABLE sessions(
    id TEXT PRIMARY KEY, agent, parent_session_id, relationship_type, started_at, ended_at,
    file_path, termination_status, message_count DEFAULT 1, is_automated DEFAULT 0,
    display_name, session_name, first_message, deleted_at, source_missing_at, session_kind);
CREATE TABLE messages(
    id INTEGER PRIMARY KEY, session_id, ordinal, timestamp, role, content, model,
    is_system DEFAULT 0, has_thinking DEFAULT 0, has_tool_use DEFAULT 0,
    is_sidechain DEFAULT 0, is_compact_boundary DEFAULT 0, content_length DEFAULT 1,
    source_type, source_subtype, prompt_source, dialogue_is_content DEFAULT 0, dialogue_text);
CREATE TABLE tool_calls(
    id INTEGER PRIMARY KEY, message_id, session_id, tool_name, category, input_json,
    result_content, result_content_length, observed_outcome, subagent_session_id);
CREATE TABLE secret_findings(session_id, message_ordinal);
"""


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / "My Documents 示例"
        self.home.mkdir()
        self.codex = self.home / "工具 Codex"
        self.index = self.home / "Office #1" / "sessions.db"

    def create_index(self):
        self.index.parent.mkdir()
        with closing(sqlite3.connect(self.index)) as db:
            db.executescript(INDEX)

    def sql(self, statement, *args):
        with closing(sqlite3.connect(self.index)) as db, db:
            return db.execute(statement, args).lastrowid

    def session(self, agent="codex", *, parent=None, path=None, automated=False,
                archived=False, kind="", name="示例任务"):
        token = str(uuid4())
        key = agent + ":" + token
        if path is None:
            if agent == "codex":
                path = self.codex / ("archived_sessions" if archived else "sessions") / (token + ".jsonl")
            else:
                path = self.home / ".gemini" / agent / "conversations" / (token + ".db")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.sql("""INSERT INTO sessions
            (id,agent,parent_session_id,relationship_type,started_at,ended_at,file_path,
             termination_status,session_kind,session_name,first_message,is_automated)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            key, agent, parent, "subagent" if parent or kind else "", AT, AT, str(path),
            "awaiting_user" if agent == "codex" else None, kind, name, "synthetic input", int(automated))
        return key

    def message(self, key, ordinal, content, *, role="assistant", model="sample", tool=False,
                projection=None):
        return self.sql("""INSERT INTO messages
            (session_id,ordinal,timestamp,role,content,model,has_tool_use,has_thinking,
             dialogue_is_content,dialogue_text) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            key, ordinal, AT, role, content, model, int(tool), int(projection is not None),
            int(not tool and projection is None), projection)

    def tool(self, key, name, args, result=None):
        message = self.message(key, 1, "synthetic tool", tool=True)
        self.sql("""INSERT INTO tool_calls
            (message_id,session_id,tool_name,input_json,result_content,result_content_length)
            VALUES(?,?,?,?,?,?)""", message, key, name, json.dumps(args), result,
            len(result) if result else None)

    def build(self, hidden=()):
        return snapshot.build(home=self.home, now=NOW, hidden=hidden,
                              index=self.index, codex_home=self.codex)

    def test_empty_home_and_missing_sources_are_silent(self):
        self.assertEqual(self.build(), dict(generatedAt=NOW, nodes=[], warnings=[], ledger=[]))
        self.assertEqual(list(self.home.iterdir()), [])
        self.create_index()
        self.assertEqual(self.build()["warnings"], [])
        self.assertEqual(self.build()["nodes"], [])

    def test_isolated_index_preview_scope_and_read_only_access(self):
        self.create_index()
        main = self.session(archived=True, name="synthetic input")
        worker = self.session(parent=main)
        review = self.session(parent=main)
        for key in (main, worker, review):
            self.message(key, 0, "synthetic input", role="user")
        self.message(main, 1, "synthetic thought", projection="**检查完成**。")
        self.message(worker, 1, "synthetic subtask")
        self.message(review, 1, "synthetic review", model="codex-auto-review")
        self.assertEqual(snapshot.build(self.home, NOW)["nodes"], [])
        before = self.index.read_bytes()
        data = self.build()
        self.assertEqual(before, self.index.read_bytes())
        self.assertEqual(data["warnings"], [])
        nodes = {node["id"]:node for node in data["nodes"]}
        self.assertEqual(nodes[main]["preview"], "检查完成。")
        self.assertEqual(nodes[main]["finishedAt"], NOW)
        self.assertEqual(nodes[worker]["parentId"], main)
        for key in (worker, review):
            self.assertNotIn("preview", nodes[key])
        self.assertEqual(nodes[review]["role"], "自动审阅")
        self.assertEqual(next(iter(data["ledger"][0]["days"].values()))["subs"],[NOW])
        self.assertNotIn("synthetic",json.dumps(data))
        self.assertEqual(self.build({main})["ledger"], [])
        with self.assertRaises(sqlite3.OperationalError):
            snapshot.read(self.index,lambda db:db.execute("DELETE FROM sessions"))

    def test_secrets_and_new_user_input_do_not_reappear(self):
        self.create_index()
        for i in range(3):
            key = self.session()
            self.message(key, 0, "synthetic input", role="user")
            self.message(key, 1, "synthetic old reply" if i else "password=synthetic")
            if i == 1:
                self.message(key, 2, "synthetic new turn", role="user")
            if i == 2:
                self.sql("INSERT INTO secret_findings VALUES(?,1)", key)
        data = self.build()
        self.assertEqual(len(data["nodes"]),3)
        self.assertTrue(all(n["preview"] == "" for n in data["nodes"]))
        self.assertNotIn("synthetic",json.dumps(data))

    def test_native_only_both_sources_and_child_ancestry(self):
        for agent in ("antigravity", "antigravity-cli"):
            base = self.home / ".gemini" / agent
            (base / "conversations").mkdir(parents=True)
            root, child = str(uuid4()), str(uuid4())
            with closing(sqlite3.connect(base / "conversation_summaries.db")) as db, db:
                db.execute("""CREATE TABLE conversation_summaries(
                    conversation_id,parent_conversation_id,agent_name,title,status,killed,
                    not_fully_idle,last_modified_time,last_user_input_time)""")
                for token, parent in ((root,None),(child,root)):
                    (base / "conversations" / (token + ".db")).touch()
                    db.execute("INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?,?)",
                               (token,parent,None,"演示","CASCADE_RUN_STATUS_RUNNING",0,0,AT,AT))
        result = self.build()
        self.assertFalse(result["warnings"])
        self.assertEqual(len(result["nodes"]),4)
        self.assertEqual(sum(bool(n["parentId"]) for n in result["nodes"]),2)
        self.assertTrue(all(n["status"] == "working" for n in result["nodes"]))

    def test_cross_agent_link_and_current_plan(self):
        self.create_index()
        owner = self.session("antigravity")
        child = self.session(kind="non-interactive")
        self.tool(owner, "run_command", {"CommandLine":"python3 cast.py run review . sample"},
                  "[会话 ID：" + child + "]")
        self.tool(child, "update_plan", {"plan":[{"step":"检查", "status":"in_progress"}]})
        nodes = {n["id"]:n for n in self.build()["nodes"]}
        self.assertEqual(nodes[child]["parentId"],owner)
        self.assertEqual(nodes[child]["delegation"],"agent-cast")
        self.assertEqual(nodes[child]["progress"]["total"],1)

    def test_portable_validation_without_posix_uid_or_directory_handles(self):
        self.create_index()
        key = self.session()
        outside = self.home / "outside.jsonl"
        outside.touch()
        self.session(path=outside)
        with patch.object(os, "getuid", None, create=True):
            self.assertEqual([n["id"] for n in self.build()["nodes"]],[key])
        self.assertTrue(snapshot._linked(SimpleNamespace(st_mode=stat.S_IFDIR,
                                                        st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)))

    def test_untrusted_path_forms(self):
        for value in (r"\\server\share\data", r"\\?\C:\data", r"C:relative",
                      r"C:\data\..\conflict", r"C:\data\file:stream"):
            with self.assertRaises(ValueError):
                snapshot._absolute(PureWindowsPath(value))
        valid = PureWindowsPath("C:/My Documents/中文/sessions.db")
        self.assertEqual(snapshot._absolute(valid),valid)
        with self.assertRaises(ValueError):
            snapshot.build(home=self.home,index="relative.db")
        with self.assertRaises(ValueError):
            snapshot.build(home=self.home,codex_home="relative")

    def test_symlink_sources_and_database_are_rejected(self):
        self.create_index()
        source = self.home / "other.jsonl"
        source.touch()
        alias = self.codex / "sessions" / "alias.jsonl"
        alias.parent.mkdir(parents=True)
        try:
            alias.symlink_to(source)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable under this account")
        self.session(path=alias)
        self.assertFalse(self.build()["nodes"])
        db_link = self.index.with_name("alias.db")
        db_link.symlink_to(self.index)
        with self.assertRaises(PermissionError):
            snapshot.read(db_link, lambda db: None)
        sidecar = Path(str(self.index) + "-wal")
        sidecar.symlink_to(source)
        self.assertTrue(self.build()["warnings"])


if __name__ == "__main__":
    unittest.main()
