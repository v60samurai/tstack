# PR watching

`skills/babysit-pr/scripts/pr-wait` watches one PR and prints one line per real event, so `babysit-pr` wakes only when something happened.

## Sub-features

- `merged` exits 0 at once for a merged PR.
- `args` rejects bad arguments with exit 2.
- `dirty` reports a conflicting branch and names `resolve-merge-conflicts`.

## How to get to it (user POV)

- `babysit-pr` runs `skills/babysit-pr/scripts/pr-wait <pr> --repo <owner/name>` under a monitor.

## Driving it with gh

Preconditions: a launched run with its env sourced, network access, and `gh auth status` logged in to an account that can read `v60samurai/tstack`. Every `pr-wait` command runs under `env HOME="$run/home" GH_TOKEN="$(gh auth token)"`, so its lock and state live in `$run/home/.local/state/pr-wait/` and never collide with a real babysit watcher.

- **Merged PR.** `env HOME="$run/home" GH_TOKEN="$(gh auth token)" skills/babysit-pr/scripts/pr-wait 3 --repo v60samurai/tstack --until any-change` exits 0 and prints `#3 merged: https://github.com/v60samurai/tstack/pull/3`. `ls "$run/home/.local/state/pr-wait"` shows `v60samurai__tstack__3.lock` and `.json`, and nothing under `~/.local/state/pr-wait/` changed. It only reads the PR.
- **Bad arguments.** `env HOME="$run/home" skills/babysit-pr/scripts/pr-wait --interval 1` exits 2 with `pr-wait: missing PR number`.
- **DIRTY line.** No live PR is kept in conflict for this. `grep -n 'dirty_line =' skills/babysit-pr/scripts/pr-wait` shows the line that tells the agent to merge the base in and resolve it with the `resolve-merge-conflicts` skill. Report this sub-feature as not driven end to end.

## Gotchas

- With `HOME` moved, `gh` has no config, so `GH_TOKEN` carries the auth. Keep the `env`: a bare prefix, `HOME="$run/home" GH_TOKEN="$(gh auth token)" pr-wait ...`, runs `gh auth token` with the moved `HOME` too, and pr-wait exits 2 with `no oauth token found for github.com`. Write the command with the literal `$(gh auth token)`, so `rec` records that text and never the token.
- A watcher that does not exit at once must be started as `<command> & track $!`, so cleanup stops it.
- Never watch a PR you would mind being read. pr-wait never writes to a PR.
