# Conflict resolution

`resolve-merge-conflicts` resolves a stopped merge of the base branch from the conflict hunks alone, then proves nothing is left before the merge is committed.

## Sub-features

- `summary` lists unmerged paths, their index stages and hunk counts.
- `detail` prints the ours, base and theirs sections of one file's hunks.
- `check` exits 1 while a path is unmerged or a changed file holds a conflict marker, and 0 once resolved.

## How to get to it (user POV)

- `modernize` step 3, `babysit-pr`'s base-branch section, and `pr-wait`'s DIRTY line send the agent to the skill.
- Stack Pilot's `restack.sh` prints the skill's name when its merge stops.

## Driving it with fixtures.sh

Preconditions: a launched run with its env sourced, and a fresh `sh .cursor/skills/verify-tstack/fixtures.sh conflict "$run/c"`, which prints `$run/c`. Below, `ctx` stands for `python3 skills/resolve-merge-conflicts/scripts/extract_conflict_context.py`. Write it out in full inside each `rec` command.

- **Summary.** `ctx --repo "$run/c"` exits 0 and prints `conflicted files: 1` and `notes.md | type=text | stages=1,2,3 | hunks=1`.
- **Detail.** `ctx --repo "$run/c" --file notes.md` exits 0 and shows `line one from feat` and `line one from main`.
- **Unresolved.** `ctx --repo "$run/c" --check` exits 1 and prints `unmerged: notes.md`.
- **Markers staged by mistake.** `git -C "$run/c" add notes.md`, then `ctx --repo "$run/c" --check` exits 1 and prints `conflict marker: notes.md:1 (staged)`.
- **Fixed only in the working copy.** After staging the markers, `printf 'line one from both\n' > "$run/c/notes.md"` without `git add`. `--check` still exits 1 and prints `notes.md:1 (staged)`, because the commit would take the staged copy.
- **Resolved.** `git -C "$run/c" add notes.md`, and `--check` exits 0 with `resolved: no unmerged paths and no conflict markers in changed files`. Then `git -C "$run/c" commit --no-edit -q` makes a merge commit: `git -C "$run/c" rev-list --parents -1 HEAD` prints three hashes and `git -C "$run/c" status --short` is empty.

## Gotchas

- The skill must say merge only, with no rebase and no force push. Check `skills/resolve-merge-conflicts/SKILL.md` still does.
- The fixture is already mid-merge. Rebuild it before rerunning the Unresolved step, because a later step resolves it.
