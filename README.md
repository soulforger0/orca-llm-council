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

## Configure models and reasoning effort per role

Run `/setup-orca-council` (or `/orca-council setup`). The setup skill queries live Orca models and lets you choose **both the model and the reasoning budget (effort) independently for each role** (`default_guest`, `reviewer`, `builder`, `inspector`, and `tiebreaker`). Every choice is validated against that exact model's live supported efforts and saved to `~/.agents/orca-council.json`.

The default reasoning effort for every role is **`inherit`**, which tracks your current session's reasoning effort and clamps automatically to the highest level a guest model supports (for example, `xhigh` passes through to `codex/gpt-6.3-astra` and clamps to `high` on `antigravity/claude-opus-5-5`). You can override any individual role to a fixed effort (`low`, `medium`, `high`, `xhigh`, `max`, etc.) whenever you want faster second opinions or deeper reviews.

| Role | Purpose | Default |
|---|---|---|
| `host` / `planner` | Current session owning requirements, shared files, arbitration, and proof checks. | Current Orca session |
| `default_guest` | Guest for Ask, Back and forth, and Hand-off. | First available family outside host (`inherit`) |
| `reviewer` | Independent plan reviewer in the Loop. | Saved `reviewer`, or outside host family (`inherit`) |
| `builder` | Implements the approved plan in the Loop. | `host`, or delegated worker in `new-child` |
| `inspector` | Fresh post-build code inspector. | Cold third family when available (`inherit`), never builder family |
| `tiebreaker` | Technical tie-break at round cap or `/orca-council challenge`. | Unused family outside host and reviewer (`inherit`) |

You can also inspect or set any role's model and reasoning effort from the terminal:

```bash
python3 skills/orca-council/scripts/council.py discover
python3 skills/orca-council/scripts/council.py config show
python3 skills/orca-council/scripts/council.py config set --role reviewer --agent codex --model gpt-6.3-astra --effort inherit
python3 skills/orca-council/scripts/council.py config set --role default_guest --agent codex --model gpt-6.2-sol --effort medium
python3 skills/orca-council/scripts/council.py config set --role inspector --agent antigravity --model claude-opus-5-5 --effort inherit
# Adjust only a role's reasoning effort later without changing its model:
python3 skills/orca-council/scripts/council.py config set --role reviewer --effort max
```

## Slash commands and levels

| Command | Behavior |
|---|---|
| `/orca-council` | Recommend which role, model, and level fit the task, then wait for confirmation. |
| `/orca-council setup` | Configure each role's model and reasoning effort individually from live Orca providers. |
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

## How it works

Every council turn splits responsibility between three pieces: your host session, `council.py`, and Orca orchestration.

```mermaid
flowchart LR
  User["You in Orca chat"] --> Host["Host agent (planner and coordinator)"]
  Host --> Helper["council.py (discover, roles, snapshot, validate)"]
  Helper -->|"--agent --model --effort"| Orca["orca orchestration worker-start / send"]
  Orca -->|"--worktree current (read-only)"| Reviewer["Guest reviewer or inspector"]
  Orca -->|"--worktree new-child (isolated)"| Builder["Guest builder"]
  Reviewer -->|"worker_done"| Host
  Builder -->|"worker_done"| Host
  Host -->|"verify snapshot, claims, and proof"| User
```

1. **Resolve live seats.** The host runs `council.py roles`. The script queries `orca agent installed --json` and `orca agent models --json`, reads `~/.agents/orca-council.json`, checks that every configured model is signed in, and returns exact `--agent`, `--model`, and `--effort` flags for each role.
2. **Enforce family separation.** `council.py` infers vendor family from the model ID first (`gemini-*` is `google`, `claude-*` is `anthropic`, `gpt-*` is `openai`). One Orca agent can supply more than one family. For example, if `claude` CLI is signed out while `antigravity` exposes both `gemini-4-neon` and `claude-opus-5-5`, and `codex` exposes `gpt-6.3-astra`, you still get all three families (`google`, `openai`, and `anthropic`).
3. **Isolate the workspace.**
   - Read-only rounds (opinions, plan reviews, cold inspections) run in `--worktree current`. Before launch, `council.py snapshot` records a SHA-256 fingerprint of tracked, staged, deleted, and untracked files. When the worker finishes, `council.py snapshot --compare` verifies that zero files changed.
   - Write rounds (own versions, hand-offs, delegated builds) run in `--worktree new-child`, giving the guest its own Git worktree so your main working tree stays untouched.
4. **Keep round 1 blind and continue in place.** The host writes a self-contained brief file without its own conclusion, starts the guest with `orca orchestration worker-start --spec-file`, and finishes its own analysis while the guest runs. Follow-up rounds reuse the same worker through `orca orchestration send --to dispatch:<id>`.
5. **Verify before trusting.** For formal Loop reviews, `council.py validate-review` enforces structured JSON (`verdict`, `summary`, `findings`, `coverage`, `limitations`), rejects `APPROVED` when any `high` or `medium` finding remains, and binds approval to the SHA-256 of `PLAN.md`. If you edit `PLAN.md`, `council.py verify-approval` rejects the stale approval.

## Examples

### 1. First-time model setup

Run this once in any Orca chat, or whenever you sign in to a new provider:

```text
/setup-orca-council
```

What happens:

1. The skill runs `council.py discover` and lists every signed-in agent, model, family, and exact supported effort levels, plus any signed-out agent.
2. For each role (`default_guest`, `reviewer`, `builder`, `inspector`, `tiebreaker`), you pick a model (or `host` for `builder`) and pick either `inherit` (the default, matching your current session's reasoning effort) or a fixed level from the exact efforts that model supports.
3. Every role is validated against live Orca models and saved independently to `~/.agents/orca-council.json`.

### 2. Blind second opinion (Ask)

Use plain words or the slash command when you want another model family to check a design, bug, or diff without seeing your host's answer first:

```text
/orca-council codex
Check why the webhook retry loop drops duplicate events in src/webhooks/queue.ts.
```

Or omit the seat to use your configured `default_guest`:

```text
Get a second opinion on our Postgres connection pool settings in src/db.ts.
```

What happens: the host snapshots the repo, launches a read-only Orca worker with a blind brief, writes its own analysis while the guest runs, verifies every file and line the guest cited, checks that the repo snapshot is unchanged, and reports agreements, disagreements, verified claims, and a recommendation.

### 3. Multi-round debate (Back and forth)

Continue right from an Ask, or request a debate directly:

```text
Push back on its second point about idempotency keys and go back and forth until you two agree.
```

```text
/orca-council
Have Codex tear this API migration draft apart before we write code. rounds=4
```

What happens: the host sends each follow-up to the same worker via `orca orchestration send --to dispatch:<id>`, citing concrete files or test outputs for every rejected point. Open debates cap at 3 rounds and informal reviews cap at 5 rounds unless you pass `rounds=N`. Unresolved points are returned with both positions instead of a forced agreement.

### 4. Isolated build or competing prototype (Hand-off)

Delegate a scoped implementation or ask a second model to make its own version side by side:

```text
Have Codex build the CSV streaming parser in src/export/csv.ts while you update the CLI flags.
```

```text
Have Claude make its own version of the onboarding empty state, then show both side by side.
```

What happens: the guest runs in `--worktree new-child --name council-<slug>`. When it finishes, the host inspects every modified and untracked file via `council.py snapshot`, runs the test or build command itself, runs up to 2 fix rounds if needed, and asks for your confirmation before merging anything into your main workspace.

### 5. Full Plan, Review, Build, and Cold Inspect (Loop)

Use the Loop for changes that are costly to get wrong, such as auth, billing, migrations, or concurrency:

```text
/orca-council loop
Add per-tenant rate limiting to the API gateway. Plan and implement it.
```

To review an existing plan without redoing discovery and requirements:

```text
/orca-council loop mode=review plan=docs/rate-limit-plan.md rounds=3
```

To have two different families review the same plan in parallel, or delegate the build:

```text
/orca-council loop with both builder=codex
```

What happens across four user checkpoints:

1. **Recon:** the host reads the codebase and presents one batched assumptions ledger with file paths.
2. **Requirements:** the host asks only decisions that change the outcome and writes `PLAN.md` and `PLAN-REVIEW-LOG.md`.
3. **Plan review:** `reviewer` runs read-only rounds returning validated JSON findings. Once `APPROVED` and verified by `council.py verify-approval`, you sign off the plan.
4. **Build and cold inspect:** `builder` implements the plan, the host runs `PROOF_CMD` itself, and a fresh `inspector` from a family that did not write the code inspects the exact Git snapshot before final delivery.

### 6. Watch council workers live inside Orca

Add `live` to any command to keep every worker tab open in Orca:

```text
/orca-council live
Go back and forth with Codex on our caching strategy and let me watch.
```

What happens: every `worker-start` includes `--keep-open` and updates the workspace card comment at phase boundaries, so you can read each model's full tab inside Orca as it works.

### 7. Break a deadlock or check a claim (Challenge)

When two models stall on a technical point or you want a cold sanity check on a shared conclusion:

```text
/orca-council challenge
Check whether the proposed unique index actually prevents race conditions under read committed isolation.
```

What happens: the host sends an anonymous read-only brief ("Position A" vs "Position B", or "Claim under check", with no model names) to `tiebreaker` and reports its assessment alongside the evidence.

### 8. Quick routing recommendation

Ask what level and seat make sense before spending tokens on a worker:

```text
/orca-council route
```

What happens: the host returns a recommendation under 200 words (stay on host or delegate one bounded step, with model and verification check) and waits for your go-ahead.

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
