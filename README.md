# Orca LLM Council

Run a cross-family LLM council directly on [Orca](https://orca.dev) orchestration. This repository packages two Agent Skills that work as slash commands inside Orca and its agent CLIs: `/orca-council` and `/setup-orca-council`.

## Why Orca-native orchestration

Rather than wrapping raw CLI subprocesses or running a separate browser panel, Orca LLM Council uses Orca's own orchestration engine (`orca orchestration worker-start`, `send`, and `worker-read`) and live model catalog (`orca agent installed` and `orca agent models`).

- **Every signed-in Orca provider works.** Discovery reads live models and reasoning efforts directly from Orca.
- **Model-family separation works even inside multi-family agents.** Each seat is tracked as `(agent, model, effort, family)`. If `antigravity` exposes both `gemini-*` and `claude-*`, Orca LLM Council treats them as separate vendor families (`google` and `anthropic`).
- **Live tabs replace a custom web viewer.** Passing `/orca-council live` starts workers with `--keep-open` so you watch every model in Orca tabs.
- **Isolated worktrees protect your working tree.** Write hand-offs and delegated builds run in `--worktree new-child`. Read-only reviews compare pre- and post-round Git snapshots to confirm zero files changed.

## Three rules

1. **No shared blind spots.** Outside opinions and plan reviews come from a different model family than the host.
2. **Whoever built it never grades it.** Post-build inspection runs in a fresh worker whose model family did not write the code. With three families available, the inspector neither planned nor reviewed the plan.
3. **The council advises. You decide.** Nothing is settled by vote. The host verifies checkable claims against real files and commands, then brings scope or taste decisions to you.

## Install

Requires Orca and Python 3.10 or newer. No extra Python packages are required.

### Install with the skills CLI

```bash
npx skills add soulforger0/orca-llm-council
```

### Install from a local clone

```bash
git clone https://github.com/soulforger0/orca-llm-council.git
cd orca-llm-council
./scripts/install.sh
```

`scripts/install.sh` symlinks `skills/orca-council` and `skills/setup-orca-council` into `~/.agents/skills/` and links them into `~/.claude/skills/`, `~/.codex/skills/`, `~/.cursor/skills/`, and `~/.gemini/config/skills/`. Pass `--copy` to copy instead of symlinking.

Open a new Orca chat session to load `/orca-council` and `/setup-orca-council`.

## Configure models per role

Run `/setup-orca-council` (or `/orca-council setup`). The setup skill queries live Orca models, asks for a reasoning budget (`large`, `medium`, or `small`), validates every choice against live Orca availability, and writes `~/.agents/orca-council.json`.

| Role | Purpose | Default |
|---|---|---|
| `host` / `planner` | Current session owning requirements, shared files, arbitration, and proof checks. | Current Orca session |
| `default_guest` | Guest for Ask, Back and forth, and Hand-off. | First available family outside host |
| `reviewer` | Independent plan reviewer in the Loop. | Saved `reviewer`, or outside host family |
| `builder` | Implements the approved plan in the Loop. | `host`, or delegated worker in `new-child` |
| `inspector` | Fresh post-build code inspector. | Cold third family when available, never builder family |
| `tiebreaker` | Technical tie-break at round cap or `/orca-council challenge`. | Unused family outside host and reviewer |

You can also inspect or edit configuration from the terminal:

```bash
python3 skills/orca-council/scripts/council.py discover
python3 skills/orca-council/scripts/council.py config show
python3 skills/orca-council/scripts/council.py roles --host-agent antigravity --host-model gemini-4-neon
```

## Slash commands and levels

| Command | Behavior |
|---|---|
| `/orca-council` | Recommend which role, model, and level fit the task, then wait for confirmation. |
| `/orca-council setup` | Configure per-role models and effort budget from live Orca providers. |
| `/orca-council route` | Return a concise routing brief without launching a worker. |
| `/orca-council <agent\|model\|family>` | Run a blind one-round Ask on that seat. |
| `/orca-council loop` | Run the full 4-phase Loop: Recon, Requirements, Plan Review, and Build + Cold Inspect. |
| `/orca-council live` | Keep every council worker tab open in Orca (`--keep-open`). |
| `/orca-council challenge` | Run one blind read-only tie-break or claim check on `tiebreaker`. |

The four escalating levels match the workflow in [`chaseai-yt/council`](https://github.com/chaseai-yt/council):

1. **Ask** ([skills/orca-council/SKILL.md](skills/orca-council/SKILL.md)): blind second opinion or competing own version.
2. **Back and forth** ([skills/orca-council/levels/back-and-forth.md](skills/orca-council/levels/back-and-forth.md)): multi-round debate or informal review continuing the same Orca worker via `orca orchestration send`.
3. **Hand-off** ([skills/orca-council/levels/hand-off.md](skills/orca-council/levels/hand-off.md)): isolated `--worktree new-child` build, own version, or split task verified by the host before integration.
4. **Loop** ([skills/orca-council/levels/loop.md](skills/orca-council/levels/loop.md)): Recon with a batched assumptions ledger, Requirements with a locked `PLAN.md`, structured JSON plan review bound to the plan SHA-256 hash, build, and cold inspection against a Git change snapshot.

## Repository layout

```text
orca-llm-council/
├── scripts/
│   ├── install.sh
│   └── validate.py
├── skills/
│   ├── orca-council/
│   │   ├── SKILL.md
│   │   ├── formats/
│   │   │   ├── ADR-FORMAT.md
│   │   │   └── CONTEXT-FORMAT.md
│   │   ├── levels/
│   │   │   ├── back-and-forth.md
│   │   │   ├── hand-off.md
│   │   │   └── loop.md
│   │   ├── scripts/
│   │   │   └── council.py
│   │   └── tests/
│   │       └── test_council.py
│   └── setup-orca-council/
│       └── SKILL.md
└── .github/workflows/validate.yml
```

## Development and verification

Run the validator and unit test suite:

```bash
python3 scripts/validate.py
```

## Acknowledgments

Role design, four-level escalation, structured review schemas, and SHA-256 plan-bound approvals are adapted from [`chaseai-yt/council`](https://github.com/chaseai-yt/council). The Orca-native multi-AI council concept is inspired by [`diqibadao/ai-council`](https://github.com/diqibadao/ai-council).

## License

MIT. See [LICENSE](LICENSE).
