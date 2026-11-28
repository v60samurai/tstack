import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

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


NOTES = "**Merge risk: low**\n\n**Alignment:** good\n\nWhy it changed.\n\n## Verification\n\nVerified commit: `abc`\n\n<details><summary>Evidence</summary>\n\nran it\n\n</details>\n"
HOME_ROW = "Home|https://x.test/b.png|https://x.test/a.png"


class PrBody(unittest.TestCase):
    def run_body(self, *args):
        return subprocess.run([sys.executable, str(PR_BODY), *args], capture_output=True, text=True)

    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False)
        f.write(text)
        f.close()
        return f.name

    def assemble(self, *args, summary="Adds a greeting.", notes=NOTES):
        return self.run_body("assemble", "--summary", summary, "--notes", self.write(notes), *args)

    def check(self, body):
        return self.run_body("check", self.write(body))

    def good(self, *args):
        r = self.assemble(*args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_assemble_orders_summary_table_prototype_notes_and_check_accepts_it(self):
        body = self.good("--row", HOME_ROW, "--row", "Brief|https://x.test/b2.png|https://x.test/a2.png", "--preview", "https://pr-12.example.app")
        order = [body.index(x) for x in ("Adds a greeting.", "| Before | After |", "**Home**", "**Brief**", "Prototype: https://pr-12.example.app", "<details><summary>Agent notes</summary>", "Merge risk:", "## Verification", "ran it")]
        self.assertEqual(order, sorted(order), body)
        self.assertTrue(body.endswith("ran it\n\n</details>\n\n</details>\n"), body[-60:])
        self.assertEqual(self.check(body).returncode, 0, self.check(body).stderr)

    def test_no_rows_and_no_preview_leave_only_the_summary_and_the_notes(self):
        body = self.good()
        self.assertTrue(body.startswith("Adds a greeting.\n\n<details><summary>Agent notes</summary>\n\n"), body)
        self.assertNotIn("Prototype", body)
        self.assertNotIn("| Before", body)
        self.assertEqual(self.check(body).returncode, 0)

    def test_agent_draft_marks_the_summary_and_survives_check(self):
        body = self.good("--agent-draft")
        self.assertTrue(body.startswith("Adds a greeting. (agent draft)\n\n"), body)
        self.assertEqual(self.check(body).returncode, 0)

    # Round 1: text glued under the summary line.
    def test_text_under_the_summary_line_is_refused(self):
        r = self.assemble(summary="Adds a greeting.\n## Why\nOutside the block.")
        self.assertEqual(r.returncode, 1)
        self.assertIn("one line", r.stderr)
        body = self.good()
        self.assertEqual(self.check(body.replace("Adds a greeting.\n", "Adds a greeting.\n## Why\nOutside the block.\n", 1)).returncode, 1)

    # Round 1: a third column.
    def test_a_third_column_is_refused(self):
        r = self.assemble("--row", "Home|https://x.test/b.png|https://x.test/a.png|https://x.test/extra.png")
        self.assertEqual(r.returncode, 1)
        self.assertIn("label|before-url|after-url", r.stderr)
        body = self.good("--row", HOME_ROW)
        three = body.replace("| Before | After |\n| --- | --- |", "| Before | After | Extra |\n| --- | --- | --- |").replace(".png>) |\n", ".png>) | extra |\n")
        self.assertNotEqual(three, body)
        self.assertEqual(self.check(three).returncode, 1)

    # Round 2: the Prototype line above the table.
    def test_prototype_above_the_table_is_refused(self):
        body = self.good("--row", HOME_ROW, "--preview", "https://pr-1.example.app")
        head, _, notes = body.partition("<details>")
        summary, table, proto, _ = head.split("\n\n")
        swapped = "\n\n".join([summary, proto, table, "<details>" + notes])
        self.assertEqual(self.check(swapped).returncode, 1)

    # Round 3: malformed tables, with no separator row or a blank line inside.
    def test_malformed_tables_are_refused(self):
        body = self.good("--row", HOME_ROW)
        for bad in (body.replace("| --- | --- |\n", ""), body.replace("| Before | After |\n", "| Before | After |\n\n"), body.replace("| Before | After |\n| --- | --- |\n", "")):
            self.assertNotEqual(bad, body)
            self.assertEqual(self.check(bad).returncode, 1, bad[:200])
        self.assertEqual(self.assemble("--row", "Home|https://x.test/b.png").returncode, 1, "two parts")
        self.assertEqual(self.assemble("--row", "Home|https://x.test/b c.png|https://x.test/a.png").returncode, 1, "a space in a URL")

    # Round 3: an early </details> that ends the Agent notes block.
    def test_an_early_closing_details_tag_is_refused(self):
        early = "**Merge risk: low**\n\n</details>\n\n## Why\n\nexposed\n\n## Verification\n"
        r = self.assemble(notes=early)
        self.assertEqual(r.returncode, 1)
        self.assertIn("close a <details>", r.stderr)
        self.assertIn("open", self.assemble(notes=NOTES + "\n<details><summary>x</summary>\n").stderr)
        good = self.good()
        self.assertEqual(self.check(good.replace("Why it changed.", "</details>\n\nWhy it changed.")).returncode, 1)
        self.assertEqual(self.check(good + "trailing text\n").returncode, 1)
        fenced = self.assemble(notes=NOTES + "\n```html\n</details>\n```\n\nInline `</details>` too.\n")
        self.assertEqual(fenced.returncode, 0, "a tag inside code is text, which GitHub does not render")

    # Round 4: an HTML comment hides a tag from GitHub, so it must not count, either way.
    def test_a_details_tag_inside_an_html_comment_does_not_count(self):
        ok = self.assemble(notes=NOTES + "\n<!-- <details> -->\n")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(self.check(ok.stdout).returncode, 0)
        r = self.assemble(notes="<!-- <details> -->\n\n</details>\n\n## Why\n\nexposed\n")
        self.assertEqual(r.returncode, 1, "the comment's tag cannot pay for the real early close")
        self.assertIn("close a <details>", r.stderr)

    # Round 4: a CRLF copy is a different body.
    def test_check_refuses_a_crlf_copy(self):
        body = self.good()
        f = self.write("")
        with open(f, "w", newline="") as h:
            h.write(body.replace("\n", "\r\n"))
        self.assertEqual(self.run_body("check", f).returncode, 1)
        crlf_notes = self.write("")
        with open(crlf_notes, "w", newline="") as h:
            h.write(NOTES.replace("\n", "\r\n"))
        r = self.run_body("assemble", "--summary", "Adds a greeting.", "--notes", crlf_notes)
        self.assertEqual(r.stdout, body, "CRLF notes assemble to the same LF body")

    # Round 3: an escaped | inside a cell is valid.
    def test_an_escaped_pipe_in_a_label_renders_in_one_cell_and_passes_check(self):
        body = self.good("--row", "Signed in \\| dark|https://x.test/b.png|https://x.test/a.png")
        self.assertIn("| **Signed in \\| dark**<br>![Signed in \\| dark, before](<https://x.test/b.png>) | **Signed in \\| dark**<br>", body)
        self.assertEqual(self.check(body).returncode, 0, self.check(body).stderr)

    def test_a_row_label_with_a_line_break_is_refused(self):
        for brk in ("\n", "\r", "\r\n"):
            r = self.assemble("--row", f"Home{brk}page|https://x.test/b.png|https://x.test/a.png")
            self.assertEqual((r.returncode, r.stdout), (1, ""), repr(brk))

    def test_assemble_never_prints_a_body_check_refuses(self):
        for label in ("Home", "Home**", "a, before](<x>)", "back\\\\slash", "&lt;", "`code`", "![x](<y>)"):
            r = self.assemble("--row", f"{label}|https://x.test/b.png|https://x.test/a.png")
            if r.returncode == 0:
                self.assertEqual(self.check(r.stdout).returncode, 0, (label, r.stdout))

    def test_summary_rules(self):
        for bad in ("Adds a retry \u2014 for uploads.", "## Summary", "- adds a retry", ""):
            self.assertEqual(self.assemble(summary=bad).returncode, 1, bad)
        self.assertEqual(self.assemble("--preview", "not a url").returncode, 1)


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

    def test_a_file_name_with_spaces_or_markup_gives_a_url_pr_body_takes(self):
        d = repo({"README.md": "x\n"})
        sh(d, "git", "remote", "add", "origin", "https://github.com/acme/widgets.git")
        head = sh(d, "git", "rev-parse", "HEAD").stdout.strip()
        shots = tempfile.mkdtemp()
        names = ["Before home.png", "a<b>#1?.png", "caf\u00e9 100%.png"]
        for n in names:
            Path(shots, n).write_bytes(b"\x89PNG")
        r = sh(d, "sh", str(PR_ASSETS), head, *[f"{shots}/{n}" for n in names], check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        urls = [l for l in r.stdout.splitlines() if l.startswith("https://")]
        self.assertEqual([unquote(urlsplit(u).path.rsplit("/", 1)[1]) for u in urls], names)
        notes = Path(shots, "notes.md")
        notes.write_text(NOTES)
        for u in urls:
            r = subprocess.run([sys.executable, str(PR_BODY), "assemble", "--summary", "Adds a greeting.", "--notes", str(notes), "--row", f"Home|{u}|{u}"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, (u, r.stderr))


class PrFlowDocs(unittest.TestCase):
    def test_every_command_that_opens_a_pr_opens_a_draft(self):
        text = (ROOT / "skills/file-pr/SKILL.md").read_text()
        rest = re.search(r"gh api repos/[^`]*?/pulls -f title[^`]*", text).group(0)
        self.assertIn("-F draft=true", rest)
        self.assertIn("gh pr create --draft", text)

    def test_council_points_at_the_step_that_gets_the_non_author_verdict(self):
        step = re.search(r"full-send's step (\d+) gets", (ROOT / "skills/council/SKILL.md").read_text())
        self.assertIsNotNone(step)
        heading = re.search(rf"^{step.group(1)}\. \*\*(.+?)\*\*", (ROOT / "skills/full-send/SKILL.md").read_text(), re.M)
        self.assertEqual(heading.group(1), "Get the non-author verdict.")


if __name__ == "__main__":
    unittest.main()
