# Merge risk

`merge-risk` rates a PR low, medium or high and names every sensitive area it touches. `file-pr` puts its block first in the PR body.

## Sub-features

- `areas-by-path` names auth, permissions, secrets, payments, PII, migrations, dependencies and infra/config paths.
- `areas-by-content` flags a credential-shaped added line and a dependency version change in `package.json`.
- `default-base` refuses to guess a base when the repository has no `origin`.
- `none` prints `none` for a branch that touches nothing sensitive.

## How to get to it (user POV)

- `file-pr` step 1 runs the `merge-risk` skill on the PR head.
- The skill's Gather step 2 runs `skills/merge-risk/scripts/sensitive-areas` from the repository root.

## Driving it with fixtures.sh

Preconditions: a launched run with its env sourced, and a fresh `sh .cursor/skills/verify-tstack/fixtures.sh sensitive "$run/s"`, which prints `$run/s`.

- **Sensitive branch.** `python3 skills/merge-risk/scripts/sensitive-areas --repo "$run/s" --base main` exits 0. The output has one tab-separated line each for `auth` (`src/auth/login.ts`), `payments` (`src/billing/invoice.ts`), `migrations` (`db/migrations/002_users.sql`), `infra/config` (`.github/workflows/ci.yml`), `dependencies` (`package.json`, a version string changed) and `secrets` (`src/client.ts`, an added line looks like a credential). `docs/guide.md` does not appear.
- **Default base.** `git -C "$run/s" branch -m main trunk`, then the script without `--base`. It exits 2 with `no base found: pass --base`, because the fixture has no `origin`.
- **Nothing sensitive.** `git -C "$run/s" switch -qc docs-only trunk`, write, add and commit `docs/other.md`, then run the script with `--base trunk`. It exits 0 and prints `none`.

## Gotchas

- The script reports what it matched. The skill tells the agent to keep every hit and explain a false positive, never to drop it. Check that `skills/merge-risk/SKILL.md` still says so when it changes.
- The Default base and Nothing sensitive steps rename `main`. Run them after Sensitive branch, or on a fresh fixture.
