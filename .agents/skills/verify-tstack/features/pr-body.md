# PR body layout

file-pr writes every body in one layout: Harshit's summary line, a Before | After table for a visible change, a `Prototype:` line when the repository deploys previews, and one `<details><summary>Agent notes</summary>` block holding everything else.

## Sub-features

- `assemble` builds the whole body from its parts: `--summary`, `--notes`, any number of `--row "label|before-url|after-url"`, `--preview` and `--agent-draft`. It refuses a summary with a newline, a dash or a leading markdown block, a row without exactly three parts, and notes whose `<details>` tags do not balance outside code.
- `check` passes a body only when reading it back into those parts and assembling them again gives the same bytes.
- `assets` commits screenshots to the `pr-assets` branch without touching HEAD, the index or the working tree, and prints the `?raw=true` URLs and the push command.

## How to get to it (user POV)

- `file-pr` runs `skills/file-pr/scripts/pr-body assemble`, then `pr-body check <body>`, and uploads screenshots with `skills/file-pr/scripts/pr-assets <head-sha> <files>`.

## Driving it

Set `B=skills/file-pr/scripts/pr-body` and `A=skills/file-pr/scripts/pr-assets`.

- **Real notes.** Write the merge-risk block and a `## Verification` section to `$run/notes.md`: `printf '**Merge risk: low**\n\n## Verification\n\n- Ran it.\n' > "$run/notes.md"`. Then `python3 $B assemble --summary "Adds a greeting." --notes "$run/notes.md" > "$run/body.md"`. The body starts with `Adds a greeting.`, then the Agent notes block, and ends with `</details>`. `python3 $B check "$run/body.md"` prints `ok: the body is exactly what assemble builds`.
- **Table and prototype.** Add `--row "Home|https://example.invalid/b.png|https://example.invalid/a.png"` twice with different labels, and `--preview https://example.invalid/pr-1`. The table comes first, one row per `--row`, then the Prototype line. `check` passes. Paste the table into GitHub's markdown preview (`gh api markdown -f text=@-`): it renders as a two-column table with both images.
- **Escaped pipe.** `--row 'Signed in \| dark|https://x.invalid/b.png|https://x.invalid/a.png'` gives one row whose label renders as `Signed in | dark` in the GitHub preview, and `check` passes.
- **Agent draft.** Add `--agent-draft`. The summary ends with `(agent draft)` and `check` passes.
- **Refusals.** A summary with a newline, a `--row` with two or four parts, and notes holding a stray `</details>` each make `assemble` exit 1 with one `pr-body:` line. A `</details>` inside a fenced code block in the notes is allowed.
- **Edited bodies.** Take a good body and move the Prototype line above the table, add a third column, drop the separator row, put a line under the summary, or append text after `</details>`. Each `check` exits 1.
- **Assets.** In the `sensitive` fixture, set `remote.origin.url` to `https://github.com/acme/widgets.git` and run `sh $A $(git -C "$run/s" rev-parse HEAD) <two png files>` from inside it. It prints two `https://github.com/acme/widgets/blob/<commit>/<sha>/<name>?raw=true` lines and `push: git push origin pr-assets`. `git status --porcelain` is empty, HEAD has not moved, and `git ls-tree -r --name-only pr-assets` lists both files. Do not run the push.

## Gotchas

- `pr-assets` fetches `origin pr-assets`. In a fixture whose origin is a fake GitHub URL the fetch fails quietly, which is expected.
