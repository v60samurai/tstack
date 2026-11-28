# PR body layout

file-pr writes every body in one layout: Harshit's summary line, a Before | After table for a visible change, a `Prototype:` line when the repository deploys previews, and one `<details><summary>Agent notes</summary>` block holding everything else.

## Sub-features

- `assemble` builds the body from its parts in that order.
- `check` refuses a body that breaks the layout: a missing or second Agent notes block, text outside it, a dash in the title or summary, a table without Before | After columns, an `(agent draft)` mark on only one of title and summary, or notes without the merge-risk block and the verdict output.
- `assets` commits screenshots to the `pr-assets` branch without touching HEAD, the index or the working tree, and prints the `?raw=true` URLs and the push command.

## How to get to it (user POV)

- `file-pr` runs `skills/file-pr/scripts/pr-body assemble`, then `pr-body check <body> --title "<title>"`, and uploads screenshots with `skills/file-pr/scripts/pr-assets <head-sha> <files>`.

## Driving it

Set `B=skills/file-pr/scripts/pr-body` and `A=skills/file-pr/scripts/pr-assets`.

- **Real notes.** In a fixture with a recorded verdict, write the merge-risk block plus `node ~/dotfiles-warp/machine/verdict/verdict.mjs body` to `$run/notes.md`. Then `python3 $B assemble --summary "Adds a greeting." --notes "$run/notes.md" > "$run/body.md"`. The body starts with `Adds a greeting.`, then the Agent notes block, and ends with `</details>`. `python3 $B check "$run/body.md" --title "feat: greet"` prints `ok: the body follows the layout`.
- **Table and prototype.** Add `--table` with a `| Before | After |` table and `--preview https://example.invalid/pr-1`. Both appear above the Agent notes block, in that order, and `check` passes.
- **Agent draft.** Add `--agent-draft`. The summary ends with `(agent draft)`. `check --title "feat: greet"` exits 1 and names `(agent draft)`. `check --title "feat: greet (agent draft)"` passes.
- **Broken bodies.** Put a `## Why` section above the block, or an em dash in the summary, or drop the block. Each `check` exits 1 with one line naming the problem.
- **Assets.** In the `sensitive` fixture, set `remote.origin.url` to `https://github.com/acme/widgets.git` and run `sh $A $(git -C "$run/s" rev-parse HEAD) <two png files>` from inside it. It prints two `https://github.com/acme/widgets/blob/<commit>/<sha>/<name>?raw=true` lines and `push: git push origin pr-assets`. `git status --porcelain` is empty, HEAD has not moved, and `git ls-tree -r --name-only pr-assets` lists both files. Do not run the push.

## Gotchas

- `pr-assets` fetches `origin pr-assets`. In a fixture whose origin is a fake GitHub URL the fetch fails quietly, which is expected.
