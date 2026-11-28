---
name: file-pr
description: File a concise pull request. Use when the user asks to file, open, or create a PR.
---

# File PR

Before filing, check whether a PR for this branch already exists. Review the
diff locally against the base branch (usually `origin/main`) to make sure its
contents match the goal.

PR titles usually become commit messages, so follow the repository's title
conventions. Look at recently merged PRs and Git history for examples. Prefer a
concise, human-readable title that explains why the change matters:

BAD

> ❌ perf(server): negotiate permessage-deflate on the websocket

GOOD

> ✅ perf(server): cut websocket frame size by 70%+ with gzipping

File only after the verifier recorded PASS for the exact HEAD (full-send
steps 2 and 3). Every body has this layout, top to bottom, and nothing else
outside the Agent notes block.

1. **Title and first line, Harshit's.** Draft a title and a one-line summary
   of what changed and why, in plain English with no em or en dashes. Show
   both to Harshit in the terminal and stop until he accepts or rewrites
   them. Use his words exactly. When nobody can answer, as in an unattended
   run, open the PR as a draft with your versions and end both with
   `(agent draft)`, so he knows to rewrite them.
2. **Before | After table, only for a change visible in the UI.** One row per
   screen or state that changed. The After images come from the
   `verify-<app>` evidence for this exact commit (`verdict.mjs show` names
   `evidence_dir`). For Before, run the same journey of the same
   `verify-<app>` skill on the base branch, in its own worktree, and capture
   the same screens. Upload both with `scripts/pr-assets <head-sha> <files>`.
   It commits them to the repository's `pr-assets` branch without touching
   your checkout and prints one `github.com/<owner>/<repo>/blob/<commit>/<path>?raw=true`
   URL per file. GitHub serves those to anyone signed in with access to the
   repository, so they render in a private repository's PR. Push that branch
   with the command it prints, through the outward guard like any push. Pass
   each screen to `pr-body` as `--row "<label>|<before-url>|<after-url>"`.
   Skip the table entirely when nothing visible changed.
3. **Prototype link, only with preview deploys.** If the repository deploys
   previews, link the one for this commit as `Prototype: <url>`. Find it with
   `gh api repos/<owner>/<repo>/deployments?sha=<head-sha>` and the
   `environment_url` of its latest status, or the preview bot's comment on the
   PR. When the repository has none, leave the line out and build nothing.
4. **Everything else in one `<details><summary>Agent notes</summary>` block:**
   the `merge-risk` block first, then the `write-pr-description` body (why,
   decisions, blast radius, where to look first), then the output of
   `node ~/dotfiles/machine/verdict/verdict.mjs body` run on the head,
   unedited. That output is the Verification section, with the verdict, the
   evidence links, the checks and the followups. When the repository's PR
   template has required sections, answer them inside this block, unless the
   template says they must sit at the top level.

Build the body only with `scripts/pr-body assemble --summary "<line>" --notes
<file> [--row "<label>|<before-url>|<after-url>"]... [--preview <url>]
[--agent-draft]`. It builds the table and the Prototype line itself and
refuses a summary that is not one line or notes whose `<details>` tags do not
balance. Never edit its output. Before filing, `scripts/pr-body check <body>`
confirms the body is still exactly what assemble builds.

End the Agent notes block with the public model name and harness that made
the changes, for example `Created with <model> in <harness>.` Include subagent
models that wrote part of the change. Use the model name the harness reports.
If model identity is unavailable, name the harness without guessing a model.

Footer lines go last inside the Agent notes block, in this order, each only
when it applies: the proof line (`full-send`), the model line, then the
harness's own attribution line if the harness requires one.

Before submission, check the title, description, quotes, and attachments for
secrets and private details.

Open a real PR rather than a draft so review bots run, unless the user or the
repository asks for a draft. A hook refuses
`gh pr create` and its REST equivalent until `verdict.mjs gate` passes for the
head. If `gh pr create` fails
because the GraphQL rate limit is used up, open it through REST with
`gh api repos/<owner>/<repo>/pulls -f title=... -f head=... -f base=... -F body=@<file>`. If the user also asked
to babysit it, continue with the `babysit-pr` skill.

Do not post a follow-up PR comment unless it serves the user's request. When a
comment is needed, use the `leaving-pr-comments` skill.
