# tstack

The agent skills I use every day, cleaned up so anyone can use them. They work
in Claude Code and Codex. Some use [T3 Code](https://github.com/pingdotgg/t3code)
features when they are available and fall back to native tools when they are
not.

## Skills

| Skill | Say | What it does |
|---|---|---|
| `council` | "council" | Gets review from three models from different providers. Runs only when you ask. |
| `babysit-pr` | "babysit" | Watches a PR through CI and review bots, and fixes the real findings. |
| `leaving-pr-comments` | (automatic) | Formats comments that an agent posts on your behalf. |
| `write-pr-description` | (automatic) | Writes a PR body whose every claim is checked against the code or a run. |
| `validate-changes-match-specs` | (used by the verifier) | Drives a branch's PRODUCT.md success criteria and reports each mismatch a run proves. |
| `resolve-merge-conflicts` | (used by `babysit-pr`) | Resolves a base-branch merge from the conflict hunks alone, then proves nothing is left. |

`write-pr-description`, `validate-changes-match-specs` and
`resolve-merge-conflicts` are adapted from [Warp's common-skills](https://github.com/warpdotdev/common-skills)
(MIT). Each keeps Warp's license in its `NOTICE` file.

Some skills call others. Install the ones they need too:

- `babysit-pr` uses `leaving-pr-comments` and `resolve-merge-conflicts`.

## Install

```bash
git clone https://github.com/t3dotgg/tstack
cp -R tstack/skills/* ~/.claude/skills/   # Claude Code
cp -R tstack/skills/* ~/.codex/skills/    # Codex
```

## Requirements

- An authenticated [GitHub CLI](https://cli.github.com) (`gh`).
- `python3` for `babysit-pr`'s `pr-wait` script.
- `council` needs subagents on other providers' models. T3 Code
  does this with `delegate_task`. Otherwise you need a harness that can run
  those models.

## Make them yours

These are starting points. Edit them. Put personal settings, like which models
sit on your council, in your `CLAUDE.md` or `AGENTS.md`, so you can update the
skills without losing them.

## License

[MIT](LICENSE)
