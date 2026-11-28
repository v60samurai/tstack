# tstack verification map

This directory is the maintained source for verifying what tstack's skills do for the agent that follows them. Read this index before driving, then use the matching feature file as the recipe.

## Baseline preconditions

- A run is launched from the tstack checkout under test, as the skill's Launch section says, and every block sources `${TMPDIR:-/tmp}/verify-tstack-$RUN_ID/env`.
- The Doctor block prints the launch head and no `doctor:` complaint.
- `python3` and `git` are on PATH. `gh` is logged in only for the PR watching journeys.
- Throwaway repositories live under `$run` and come from `.cursor/skills/verify-tstack/fixtures.sh`.
- Never drive a repository, PR watcher or process this run did not start.

## Driving conventions

- Run every command from the tstack checkout (the env file moves there) unless a journey says otherwise.
- Build a fresh fixture for each journey that changes a repository.
- Git identity comes from the env file. Do not pass `-c user.name` or `-c user.email`.
- Treat each command as literal. Keep quoted names, paths and flags unchanged.
- A PR is only ever read, through `pr-wait`, under `env HOME="$run/home"` so its lock and state stay inside the run.

## Proof and skip reporting

- Run each proving command through `rec <feature-id> <name> '<command>'`, which keeps the command, its exit code and its full output in `$ev`.
- Add the proving lines and the end state, such as `git -C <fixture> status --short`, under each step in `$ev/evidence.md`.
- A command whose output or exit code differs from the journey fails the journey. Record what it printed instead.
- Report an unreachable journey with the attempted command and the unmet precondition.
- Do not report a skipped entry point as verified through a different one.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing the behavior the agent sees. It then uses exactly four H2 sections in this order.

1. `Sub-features` lists short IDs with one line for each behavior.
2. `How to get to it (user POV)` lists every entry point an agent reaches it from.
3. `Driving it with <harness>` starts with `Preconditions:` and uses labeled bullets that pair each action with an exact command and observable result.
4. `Gotchas` lists traps that can waste or invalidate a verification run.

## Features

- [Merge risk](./merge-risk.md) covers `merge-risk` and `file-pr`: sensitive areas by path and content, the default base, and a branch with nothing sensitive.
- [Conflict resolution](./conflicts.md) covers `resolve-merge-conflicts`, reached from `modernize`, `babysit-pr` and Stack Pilot: summary, detail and the `--check` gate.
- [PR watching](./pr-wait.md) covers `babysit-pr`'s `pr-wait`: a merged PR, bad arguments and the DIRTY line.
- [Skill wiring](./wiring.md) covers every skill: frontmatter, the paths each SKILL.md names, and license credits.
