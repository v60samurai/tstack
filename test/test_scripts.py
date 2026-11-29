import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFLICTS = ROOT / "skills/resolve-merge-conflicts/scripts/extract_conflict_context.py"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def sh(cwd, *args, check=True):
    return subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, text=True, check=check)


def repo(files):
    d = tempfile.mkdtemp()
    sh(d, "git", "init", "-q", "-b", "main")
    sh(d, "git", "config", "core.hooksPath", "/dev/null")
    for name, text in files.items():
        Path(d, name).parent.mkdir(parents=True, exist_ok=True)
        Path(d, name).write_text(text)
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-qm", "base")
    return d


def commit(d, files, msg):
    for name, text in files.items():
        Path(d, name).parent.mkdir(parents=True, exist_ok=True)
        Path(d, name).write_text(text)
    sh(d, "git", "add", "-A")
    sh(d, "git", "commit", "-qm", msg)


class ConflictCheck(unittest.TestCase):
    def conflicted(self):
        d = repo({"a.txt": "one\n"})
        sh(d, "git", "switch", "-qc", "feat")
        commit(d, {"a.txt": "feat side\n"}, "feat")
        sh(d, "git", "switch", "-q", "main")
        commit(d, {"a.txt": "main side\n"}, "main")
        sh(d, "git", "switch", "-q", "feat")
        self.assertNotEqual(sh(d, "git", "merge", "main", check=False).returncode, 0)
        return d

    def check(self, d):
        return sh(d, sys.executable, str(CONFLICTS), "--check", check=False)

    def test_summary_names_the_conflicted_file_and_hunk(self):
        d = self.conflicted()
        r = sh(d, sys.executable, str(CONFLICTS), "--file", "a.txt", check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("feat side", r.stdout)
        self.assertIn("main side", r.stdout)

    def test_check_fails_while_a_path_is_unmerged(self):
        r = self.check(self.conflicted())
        self.assertEqual(r.returncode, 1)
        self.assertIn("unmerged: a.txt", r.stdout)

    def test_check_fails_when_markers_were_staged(self):
        d = self.conflicted()
        sh(d, "git", "add", "a.txt")
        r = self.check(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("conflict marker: a.txt:1 (staged)", r.stdout)

    def test_check_fails_when_markers_stay_staged_after_the_working_copy_is_fixed(self):
        d = self.conflicted()
        sh(d, "git", "add", "a.txt")
        Path(d, "a.txt").write_text("both sides\n")
        r = self.check(d)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("a.txt:1 (staged)", r.stdout)
        self.assertNotIn("(working copy)", r.stdout)

    def test_check_reads_staged_markers_in_a_non_ascii_path(self):
        d = repo({"café.txt": "one\n"})
        sh(d, "git", "switch", "-qc", "feat")
        commit(d, {"café.txt": "feat side\n"}, "feat")
        sh(d, "git", "switch", "-q", "main")
        commit(d, {"café.txt": "main side\n"}, "main")
        sh(d, "git", "switch", "-q", "feat")
        sh(d, "git", "merge", "main", check=False)
        sh(d, "git", "add", "café.txt")
        Path(d, "café.txt").write_text("both sides\n")
        r = self.check(d)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("café.txt:1 (staged)", r.stdout)

    def test_check_passes_once_resolved(self):
        d = self.conflicted()
        Path(d, "a.txt").write_text("both sides\n")
        sh(d, "git", "add", "a.txt")
        r = self.check(d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("resolved", r.stdout)


if __name__ == "__main__":
    unittest.main()
