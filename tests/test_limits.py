"""Offline tests using only invented Codex observations and temporary paths."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path, PureWindowsPath
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import limits


NOW = 1800000000


def window(minutes=300, used=27.5, reset=NOW + 300):
    return {"used_percent": used, "window_minutes": minutes, "resets_at": reset}


def event(at=NOW, **fields):
    stamp = datetime.fromtimestamp(at, timezone.utc).isoformat().replace("+00:00", "Z")
    return json.dumps({"timestamp": stamp, "type": "event_msg",
                       "payload": {"type": "token_count",
                                   "rate_limits": {"limit_id": "codex", **fields}}}) + "\n"


class LocalQuotaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.profile = Path(tmp.name).resolve()
        self.home = self.profile / "工作 目录" / ".codex"
        self.day = self.home / "sessions" / "2027" / "01" / "15"
        self.day.mkdir(parents=True)
        self.file = self.day / "rollout-demo.jsonl"
        user = patch.object(Path, "home", return_value=self.profile)
        user.start()
        self.addCleanup(user.stop)

    def read(self):
        return limits.quota("codex", self.home, NOW)

    def write(self, data):
        self.file.write_bytes(data.encode("utf-8"))

    def test_unicode_path_and_only_allowlisted_fields(self):
        self.write(event(primary=window(), secondary=window(10080, 10, None),
                         limit_name="unrelated", credits={"unrelated": "hidden"}))
        with patch.object(limits.time, "time", return_value=NOW):
            self.assertEqual(limits.quota("codex", self.home), {
                "at": NOW, "source": "session", "rows": [
                    {"label": "Codex", "minutes": 300, "remaining": 72.5, "reset": NOW + 300},
                    {"label": "Codex", "minutes": 10080, "remaining": 90, "reset": 0}]})

    def test_other_providers_do_not_read_files(self):
        self.write(event(primary=window()))
        with patch.object(os, "open", side_effect=AssertionError), \
                patch.object(os, "scandir", side_effect=AssertionError):
            for agent in ("antigravity", "antigravity-cli", "other", None):
                self.assertEqual(limits.quota(agent, self.home, NOW), {})

    def test_latest_timestamp_across_days_wins_over_mtime(self):
        previous = self.day.with_name("14")
        previous.mkdir()
        other = previous / self.file.name
        other.write_text(event(NOW - 1.5, primary=window(60)) +
                         event(NOW - 1.1, primary=window(120)).replace(".900000Z", ".900000123Z"),
                         encoding="utf-8")
        os.utime(other, (NOW - 800, NOW - 800))
        self.write(event(NOW - 2, primary=window()) +
                   event(limit_id="review", primary=window(30)) +
                   event(NOW + 100, primary=window(600)) + '{"timestamp":')
        os.utime(self.file, (NOW, NOW))
        got = self.read()
        self.assertEqual(got["at"], NOW - 2)
        self.assertEqual(got["rows"][0]["minutes"], 120)

    def test_drop_expired_windows_without_reviving_old_data(self):
        self.write(event(primary=window(reset=NOW), secondary=window(10080, 100)))
        self.assertEqual(self.read()["rows"], [
            {"label": "Codex", "minutes": 10080, "remaining": 0, "reset": NOW + 300}])
        self.write(event(NOW - 200, primary=window()) +
                   event(NOW - 100, primary=window(reset=NOW - 1)))
        self.assertEqual(self.read(), {})

    def test_legacy_observation_preserves_timestamp_and_clamps_percentages(self):
        old = NOW - 3600
        self.write(event(old, primary=window(1440, -1, 0),
                         secondary=window(10080, 101)).replace('"limit_id": "codex", ', ''))
        got = self.read()
        self.assertEqual(got["at"], old)
        self.assertEqual([r["remaining"] for r in got["rows"]], [100, 0])

    def test_missing_invalid_and_non_quota_events(self):
        for home in (None, self.home / "absent", Path(".codex"), self.home / ".." / ".codex"):
            self.assertEqual(limits.quota("codex", home, NOW), {})
        self.assertEqual(self.read(), {})
        valid = event(primary=window())
        self.write("null\n{invalid}\n" +
                   valid.replace('"event_msg"', '"response_item"') +
                   valid.replace('"token_count"', '"other"') +
                   valid.replace('"codex"', '"other"') +
                   valid.replace("Z", "") +
                   event(primary=window(0), secondary=window(used=True)) +
                   event(primary=window(used="40"), secondary=window(used=float("nan"))) +
                   event(primary=window(reset="x"), secondary=window(used=float("inf"))) +
                   event(primary=window(), junk="x" * limits._LINE))
        self.assertEqual(self.read(), {})

    def test_rejects_symlinks_at_file_and_directory_levels(self):
        source = self.profile / "other.jsonl"
        source.write_text(event(primary=window()), encoding="utf-8")
        try:
            self.file.symlink_to(source)
        except (NotImplementedError, OSError):
            self.skipTest("Creating symlinks requires additional platform privileges")
        self.assertEqual(self.read(), {})
        self.file.unlink()
        source.rename(self.file)
        self.assertTrue(self.read())
        alias = self.profile / "alias"
        alias.symlink_to(self.home.parent, target_is_directory=True)
        self.assertEqual(limits.quota("codex", alias / ".codex", NOW), {})
        moved = self.profile / "elsewhere"
        self.day.rename(moved)
        self.day.symlink_to(moved, target_is_directory=True)
        self.assertEqual(self.read(), {})

    def test_hard_links_and_non_rollouts_are_ignored(self):
        outside = self.profile / "other.jsonl"
        outside.write_text(event(primary=window()), encoding="utf-8")
        os.link(outside, self.file)
        self.assertEqual(self.read(), {})
        self.file.unlink()
        outside.rename(self.day / "other.jsonl")
        self.assertEqual(self.read(), {})

    @unittest.skipUnless(os.name == "posix", "POSIX ownership and FIFOs")
    def test_uid_and_descriptor_rechecked(self):
        os.mkfifo(self.file)
        self.assertEqual(self.read(), {})
        self.file.unlink()
        self.write(event(primary=window()))
        with patch.object(os, "geteuid", return_value=os.getuid() + 1):
            self.assertEqual(self.read(), {})
        real = os.fstat

        def foreign(fd):
            info = real(fd)
            if stat.S_ISREG(info.st_mode):
                parts = list(info)
                parts[4] = os.getuid() + 1
                return os.stat_result(parts)
            return info

        with patch.object(os, "fstat", side_effect=foreign), patch.object(os, "read") as read:
            self.assertEqual(self.read(), {})
            read.assert_not_called()

    def test_identity_change_before_read(self):
        self.write(event(primary=window()))
        with patch.object(os.path, "samestat", return_value=False), patch.object(os, "read") as read:
            self.assertEqual(self.read(), {})
            read.assert_not_called()

    def test_windows_profile_and_reparse_points(self):
        profile = PureWindowsPath("C:/Users/演示用户")
        with patch.object(limits, "_WINDOWS", True), patch.object(Path, "home", return_value=profile):
            self.assertTrue(limits._local_home(profile / ".codex"))
            for path in (PureWindowsPath("//server/share/.codex"), PureWindowsPath("C:/other/.codex"),
                         profile / ".." / ".codex", profile / "name:stream", profile / ".. " / ".codex"):
                self.assertFalse(limits._local_home(path))
        junction = SimpleNamespace(st_mode=stat.S_IFDIR,
                                   st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        self.assertTrue(limits._is_link(junction))

    def test_path_based_reader_and_bounded_io(self):
        self.write("x" * limits._TAIL + "\n" + event(primary=window()))
        # Exercise the directory path fallback even on hosts with dir_fd support.
        with patch.object(limits, "_WINDOWS", True), patch.object(limits, "_local_home", return_value=True):
            self.assertTrue(self.read())
        self.file.unlink()
        for index in range(limits._FILES + 2):
            file = self.day / f"rollout-{index}.jsonl"
            file.write_bytes(event(primary=window()).encode() + b"x" * limits._TAIL + b"\n")
        with patch.object(os, "read", wraps=os.read) as read:
            self.assertEqual(self.read(), {})
            self.assertEqual(read.call_count, limits._FILES)
            self.assertTrue(all(call.args[1] <= limits._TAIL for call in read.call_args_list))


if __name__ == "__main__":
    unittest.main()
