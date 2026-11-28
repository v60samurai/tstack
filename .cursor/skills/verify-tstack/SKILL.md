---
name: verify-tstack
description: Drive tstack, a set of agent PR skills, through the CLI scripts and commands its SKILL.md files name, against throwaway git repositories. No browser and no server. Use mid-feature to prove a tstack change works, or as the ship-time non-author verifier of a tstack PR.
---

# verify-tstack

tstack is a set of agent skills (`skills/<name>/SKILL.md`) plus a few scripts they call. Its user is an agent following a skill, and its surface is the shell. Verifying a change means running what the changed skill tells that agent to run, on a throwaway repository the run builds, and observing the output and the repository state. Reading a SKILL.md alone proves nothing.

Every run is isolated by its `RUN_ID`. It uses no locks, slots or queues. It never drives a repository, PR watcher or process it did not start.

## Launch

Nothing stays running: a launch makes the run's scratch folder, its evidence folder and its env file. Run it from the tstack checkout under test:

```sh
cd <tstack checkout>
RUN_ID=${RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$$}
run=${TMPDIR:-/tmp}/verify-tstack-$RUN_ID
ev=$HOME/.cache/verify-tstack/runs/$RUN_ID
mkdir -p "${ev%/*}" && mkdir "$ev" && mkdir "$run" || { echo "verify-tstack: RUN_ID $RUN_ID is in use, refusing to share it" >&2; exit 1; }
mkdir "$run/home"
cat > "$run/env" <<EOF
export RUN_ID='$RUN_ID' run='$run' ev='$ev' repo='$(pwd)' head='$(git rev-parse HEAD)'
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=verify GIT_AUTHOR_EMAIL=verify@example.invalid GIT_COMMITTER_NAME=verify GIT_COMMITTER_EMAIL=verify@example.invalid
EOF
cat >> "$run/env" <<'EOF'
cd "$repo"
# rec <feature-id> <name> '<command>': run it, keep its full output in $ev/<name>.out, log command and exit code.
rec() { sh -c "$3" >"$ev/$2.out" 2>&1; c=$?; printf '### %s: %s\n\n    %s\n\nexit %s, full output in %s.out\n\n' "$1" "$2" "$3" "$c" "$2" >>"$ev/evidence.md"; cat "$ev/$2.out"; echo "exit $c"; }
started() { ps -o lstart= -p "$1" 2>/dev/null | tr -s ' ' | sed 's/^ //; s/ $//'; }
track() { echo "$1 $(started "$1")" >>"$run/pids"; }
EOF
. "$run/env"
printf '# verify-tstack %s\n\nhead %s, checkout %s\n\n' "$RUN_ID" "$head" "$repo" > "$ev/evidence.md"
echo "RUN_ID=$RUN_ID"
```

Agent shells drop variables between calls, so every later block starts by sourcing the env file with the printed id. It restores `run`, `ev`, `repo` and `head`, moves to the checkout, and sets a git identity that ignores your global and system config:

```sh
RUN_ID=<id>; . "${TMPDIR:-/tmp}/verify-tstack-$RUN_ID/env"
```

The launch is ready when it prints `RUN_ID=` and `$ev/evidence.md` exists. A failed `mkdir` means another run holds that id. Pick a new id. Never reuse its folders.

## Doctor

Read-only. Run it first, and again whenever anything looks off:

```sh
RUN_ID=<id>; . "${TMPDIR:-/tmp}/verify-tstack-$RUN_ID/env"
python3 --version && git --version
[ "$(git rev-parse HEAD)" = "$head" ] && echo "doctor: head $head" || echo "doctor: HEAD moved since launch, relaunch"
for f in skills/merge-risk/scripts/sensitive-areas skills/resolve-merge-conflicts/scripts/extract_conflict_context.py skills/babysit-pr/scripts/pr-wait .cursor/skills/verify-tstack/fixtures.sh; do test -x "$f" || echo "doctor: $f is not executable"; done
```

Only before a `pr-wait` journey, also run `gh auth status 2>&1 | grep -m1 'Logged in'`. Nothing else needs the network.

The repository's own check is `python3 -I test/test_scripts.py`. It is not part of a drive. Run it separately on the commit under test.

## Drive

`features/README.md` is the map: its conventions first, then the file for each feature the change touches, and the sibling skills it names. Each journey is a list of exact commands. Run them through `rec` so each one lands in the evidence:

```sh
RUN_ID=<id>; . "${TMPDIR:-/tmp}/verify-tstack-$RUN_ID/env"
sh .cursor/skills/verify-tstack/fixtures.sh conflict "$run/c"
rec conflicts-check check 'python3 skills/resolve-merge-conflicts/scripts/extract_conflict_context.py --repo "$run/c" --check'
```

A command whose output or exit code differs from what the journey states fails the journey. Record the difference. Never weaken a journey to make it pass.

## Evidence

Everything goes in `$ev` (`~/.cache/verify-tstack/runs/<RUN_ID>/`). `rec` writes each step's full output to `$ev/<name>.out` and appends to `$ev/evidence.md` the feature id, the exact command and its exit code. After each step, append the lines that prove the point and the end state, for example `git -C "$run/c" status --short` for a journey that changes a repository. Copy any other file you cite into `$ev`. Never write a token, a `gh auth token` value or an `Authorization` header into `$ev`.

Proof standards: run the script or command the skill names, not an internal function. Capture the action and the resulting state. Mark a sub-feature the journey says is not driven end to end as not driven, never as verified.

## Cleanup

Stop only what this run started, remove its scratch folder, and show that the evidence survived:

```sh
RUN_ID=<id>; . "${TMPDIR:-/tmp}/verify-tstack-$RUN_ID/env"
[ ! -f "$run/pids" ] || while read -r pid start; do if [ -n "$start" ] && [ "$(started "$pid")" = "$start" ]; then kill "$pid"; else echo "cleanup: pid $pid is not confirmed as this run's, left alone"; fi; done < "$run/pids"
rm -rf "$run"
ls "$ev"
```

A pid is killed only when its start time still matches the one `track` recorded, so a reused pid is left alone. With no recorded start time, as in a sandbox that denies `ps`, cleanup leaves the pid alone and prints it, so stop that process by the handle you started it with. Run cleanup after a failed attempt too.

## Helpers

`.cursor/skills/verify-tstack/fixtures.sh <kind> <dir>` builds a throwaway repository and prints its path. It is executable. Neither kind has a remote or runs hooks.

```sh
sh .cursor/skills/verify-tstack/fixtures.sh sensitive "$run/s"   # a feat branch touching auth, billing, a migration, CI, a lockfile and a credential
sh .cursor/skills/verify-tstack/fixtures.sh conflict "$run/c"    # a feat branch whose merge of main stopped on a conflict in notes.md
```

`rec`, `track` and `started` come from the env file. Start a background process with `<command> & track $!` so cleanup can stop it.
