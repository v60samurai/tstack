import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AREAS = ROOT / "skills/merge-risk/scripts/sensitive-areas"
CONFLICTS = ROOT / "skills/resolve-merge-conflicts/scripts/extract_conflict_context.py"
PR_BODY = ROOT / "skills/file-pr/scripts/pr-body"
PR_ASSETS = ROOT / "skills/file-pr/scripts/pr-assets"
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


class SensitiveAreas(unittest.TestCase):
    def run_on(self, files):
        d = repo({"README.md": "x\n", "package.json": '{\n  "scripts": {"t": "a"},\n  "dependencies": {"left-pad": "^1.0.0"}\n}\n'})
        sh(d, "git", "switch", "-qc", "feat")
        commit(d, files, "change")
        r = sh(d, sys.executable, str(AREAS), "--base", "main", check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {tuple(line.split("\t")[:2]) for line in r.stdout.splitlines()}, r.stdout

    def test_each_sensitive_area_is_named_by_path(self):
        found, _ = self.run_on({
            "src/auth/login.ts": "x\n",
            "src/billing/invoice.ts": "x\n",
            "db/migrations/001_users.sql": "x\n",
            ".github/workflows/ci.yml": "x\n",
            "app/rbac.py": "x\n",
            "app/user_data/export.py": "x\n",
            "pnpm-lock.yaml": "x\n",
            ".env.production": "x\n",
            "docs/guide.md": "x\n",
        })
        for area, path in [("auth", "src/auth/login.ts"), ("payments", "src/billing/invoice.ts"),
                           ("migrations", "db/migrations/001_users.sql"), ("infra/config", ".github/workflows/ci.yml"),
                           ("permissions", "app/rbac.py"), ("PII", "app/user_data/export.py"),
                           ("dependencies", "pnpm-lock.yaml"), ("secrets", ".env.production")]:
            self.assertIn((area, path), found)
        self.assertFalse(any(p == "docs/guide.md" for _, p in found), "a plain doc is not sensitive")

    def test_a_version_bump_in_package_json_is_a_dependency_change(self):
        found, _ = self.run_on({"package.json": '{\n  "scripts": {"t": "a"},\n  "dependencies": {"left-pad": "^1.3.0"}\n}\n'})
        self.assertIn(("dependencies", "package.json"), found)

    def test_a_scripts_only_package_json_change_is_not_a_dependency_change(self):
        found, out = self.run_on({"package.json": '{\n  "scripts": {"t": "b"},\n  "dependencies": {"left-pad": "^1.0.0"}\n}\n'})
        self.assertEqual(out.strip(), "none", out)

    def test_a_non_ascii_path_is_read_as_itself(self):
        found, _ = self.run_on({"src/café/auth.ts": "x\n", "src/café.ts": 'const API_KEY = "abcdef123456"\n'})
        self.assertIn(("auth", "src/café/auth.ts"), found)
        self.assertIn(("secrets", "src/café.ts"), found)

    def test_an_added_credential_is_flagged_whatever_the_path(self):
        found, _ = self.run_on({"src/client.ts": 'const API_KEY = "abcdef123456"\n'})
        self.assertIn(("secrets", "src/client.ts"), found)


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


NOTES = "**Merge risk: low**\n\n**Alignment:** good\n\nWhy it changed.\n\n## Verification\n\nVerified commit: `abc`\n"
TABLE = "| Before | After |\n| --- | --- |\n| ![before](https://x/b.png) | ![after](https://x/a.png) |"


class PrBody(unittest.TestCase):
    def run_body(self, *args, stdin=None):
        return subprocess.run([sys.executable, str(PR_BODY), *args], capture_output=True, text=True, input=stdin)

    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False)
        f.write(text)
        f.close()
        return f.name

    def check(self, body, title=None):
        return self.run_body("check", self.write(body), *(["--title", title] if title else []))

    def test_assemble_puts_summary_table_prototype_then_one_notes_block(self):
        r = self.run_body("assemble", "--summary", "Briefs home shows the SP count.", "--notes", self.write(NOTES),
                          "--table", self.write(TABLE), "--preview", "https://pr-12.example.app")
        self.assertEqual(r.returncode, 0, r.stderr)
        body = r.stdout
        order = [body.index(x) for x in ("Briefs home shows", "| Before | After |", "Prototype: https://pr-12.example.app", "<details><summary>Agent notes</summary>", "Merge risk:", "## Verification", "</details>")]
        self.assertEqual(order, sorted(order), body)
        self.assertEqual(self.check(body).returncode, 0, self.check(body).stdout)

    def test_assemble_refuses_a_table_with_a_third_column(self):
        r = self.run_body("assemble", "--summary", "Adds a greeting.", "--notes", self.write(NOTES),
                          "--table", self.write("| Before | After | Extra |\n| --- | --- | --- |\n| a | b | c |"))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("exactly two cells", r.stderr)

    def test_no_ui_and_no_preview_leave_only_the_summary_and_the_notes(self):
        r = self.run_body("assemble", "--summary", "Retries the flaky upload.", "--notes", self.write(NOTES))
        self.assertTrue(r.stdout.startswith("Retries the flaky upload.\n\n<details><summary>Agent notes</summary>"), r.stdout)
        self.assertNotIn("Prototype", r.stdout)
        self.assertNotIn("| Before", r.stdout)

    def test_an_agent_draft_marks_the_summary_and_must_mark_the_title(self):
        body = self.run_body("assemble", "--summary", "Adds a retry.", "--notes", self.write(NOTES), "--agent-draft").stdout
        self.assertTrue(body.startswith("Adds a retry. (agent draft)"), body)
        self.assertEqual(self.check(body, "fix: retry uploads (agent draft)").returncode, 0)
        r = self.check(body, "fix: retry uploads")
        self.assertEqual(r.returncode, 1)
        self.assertIn("(agent draft)", r.stdout)

    def test_check_refuses_dashes_extra_sections_and_a_missing_or_second_notes_block(self):
        cases = {
            "Adds a retry \u2014 for uploads.\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "dash",
            "Adds a retry.\n\n## Why\n\nbecause\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "outside Agent notes",
            "Adds a retry.\n\n" + NOTES: "exactly one Agent notes block",
            "Adds a retry.\n\n" + ("<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n") * 2: "exactly one Agent notes block",
            "Adds a retry.\n\n| A | B |\n| - | - |\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "Before | After",
            "## Summary\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "line 1",
            "Adds a retry.\n\n<details><summary>Agent notes</summary>\n\nWhy.\n\n</details>\n": "merge-risk",
            "Adds a retry.\n\nPrototype: https://pr-1.example.app\n\n" + TABLE + "\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "the table goes above the Prototype line",
            "Adds a retry.\n\nPrototype: https://a.example.app\n\nPrototype: https://b.example.app\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "only one Prototype line",
            "Adds a retry.\n\n<details><summary>Agent notes</summary>\n" + NOTES + "\n</details>\n": "blank line after the Agent notes summary",
            "Adds a retry.\n## Why\nOutside the block.\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "one line",
            "Adds a retry.\n\n| Before | After | Extra |\n| --- | --- | --- |\n| a | b | c |\n\n<details><summary>Agent notes</summary>\n\n" + NOTES + "\n</details>\n": "Before | After",
        }
        for body, needle in cases.items():
            r = self.check(body)
            self.assertEqual(r.returncode, 1, body)
            self.assertIn(needle, r.stdout, body)


class PrAssets(unittest.TestCase):
    def test_screenshots_land_on_pr_assets_without_touching_the_checkout(self):
        origin = tempfile.mkdtemp()
        sh(origin, "git", "init", "-q", "--bare", "-b", "main")
        d = repo({"README.md": "x\n"})
        sh(d, "git", "remote", "add", "origin", "https://github.com/acme/widgets.git")
        sh(d, "git", "config", "remote.origin.pushurl", origin)
        sh(d, "git", "config", "remote.origin.url", origin)
        head = sh(d, "git", "rev-parse", "HEAD").stdout.strip()
        shots = tempfile.mkdtemp()
        for n in ("before-home.png", "after-home.png"):
            Path(shots, n).write_bytes(b"\x89PNG fake " + n.encode())
        r = sh(d, "sh", str(PR_ASSETS), head, f"{shots}/before-home.png", f"{shots}/after-home.png", check=False)
        self.assertEqual(r.returncode, 2, "a non-GitHub origin is refused")
        sh(d, "git", "config", "remote.origin.url", "https://github.com/acme/widgets.git")
        r = sh(d, "sh", str(PR_ASSETS), head, f"{shots}/before-home.png", f"{shots}/after-home.png", check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        commit = sh(d, "git", "rev-parse", "pr-assets").stdout.strip()
        self.assertIn(f"https://github.com/acme/widgets/blob/{commit}/{head}/after-home.png?raw=true", r.stdout)
        self.assertIn("push: git push origin pr-assets", r.stdout)
        self.assertEqual(sh(d, "git", "ls-tree", "-r", "--name-only", "pr-assets").stdout.split(), [f"{head}/after-home.png", f"{head}/before-home.png"])
        self.assertEqual(sh(d, "git", "rev-parse", "HEAD").stdout.strip(), head, "HEAD did not move")
        self.assertEqual(sh(d, "git", "status", "--porcelain").stdout, "", "index and working tree untouched")
        self.assertEqual(sh(d, "git", "branch", "--show-current").stdout.strip(), "main")
        r2 = sh(d, "sh", str(PR_ASSETS), "def456", f"{shots}/after-home.png", check=False)
        self.assertEqual(sh(d, "git", "rev-parse", "pr-assets^").stdout.strip(), commit, "a second upload builds on the first")
        self.assertIn(f"{head}/before-home.png", sh(d, "git", "ls-tree", "-r", "--name-only", "pr-assets").stdout)


if __name__ == "__main__":
    unittest.main()
