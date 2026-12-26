# Orca LLM Council

Run a general-purpose, cross-family LLM council directly on [Orca](https://orca.dev) orchestration. This repository packages two Agent Skills that work as slash commands inside Orca and its agent CLIs: `/orca-council` and `/setup-orca-council`.

Orca LLM Council is designed for inquiry, research, critique, and decision-making across any domain (investing, business strategy, product analysis, architecture trade-offs, writing, and debugging diagnosis). It stays read-only and advisory rather than acting as a coding build runner.

## Why Orca-native orchestration

Rather than wrapping raw CLI subprocesses or running a separate browser panel, Orca LLM Council uses Orca's native orchestration engine (`orca orchestration worker-start`, `send`, and `worker-read`) and live model catalog (`orca agent installed` and `orca agent models`).

- **Every signed-in Orca provider works.** Live discovery reads every installed agent, model ID, and exact list of supported reasoning efforts directly from Orca.
- **Model-family separation works even inside multi-family agents.** Each seat is tracked as `(agent, model, effort, family)`. If `antigravity` exposes both `gemini-*` and `claude-*`, Orca LLM Council treats them as separate vendor families (`google` and `anthropic`).
- **Automatic outside-family guest selection.** Running `/orca-council <question>` never requires a `<seat>` argument. If you switch host agents (for example from Antigravity to Codex), `council.py` automatically swaps in a guest outside your current host family.
- **Dynamic Research workflows.** For complex open-ended questions, the host breaks down the problem, chooses the stages needed, auto-assigns cross-family guests and roles, and synthesizes a verified Decision Brief.
- **Live tabs inside Orca.** Passing `/orca-council live` adds `--keep-open` so you can watch every council worker tab in real time inside Orca.

## Three rules

1. **No shared blind spots.** Every guest runs a model family outside the host's family whenever another family is signed in on Orca. In Research mode, when a task needs more slots than active author families, slots distribute across all active author families first before reusing families round-robin across distinct angles (excluding any reserved critic family when opt-in critique reserves an outside critic, such as with `--reserved-critic` or 4+ families).
2. **Blind first pass.** Guests never see the host's conclusion or each other's answers in round 1.
3. **The council advises. You decide.** Nothing is settled by vote or averaged into vague prose. The host checks verifiable claims against live sources or files and surfaces real disagreements alongside evidence.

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

Run `/setup-orca-council` (or `/orca-council setup`). The setup skill queries live Orca models and lets you choose **both the model and the reasoning budget (effort) independently for each role** (`default_guest`, `researcher`, `critic`, and `chair`). Every choice is validated against that exact model's live supported efforts and saved to `~/.agents/orca-council.json`.

The default reasoning effort for every role is **`inherit`**, which tracks your current session's reasoning effort and clamps downward to the highest supported level at or below the host effort (for example, `xhigh` passes through to `codex/gpt-6.3-astra` and clamps to `high` on `antigravity/claude-opus-5-5`; if a guest only supports higher levels, `--effort` is omitted with a warning instead of silently bumping upward). You can override any individual role to a fixed effort (`low`, `medium`, `high`, `xhigh`, `max`, etc.) whenever you want faster second opinions or deeper analysis. Each role keeps its own effort policy even when a host switch substitutes its model.

| Role | Purpose | Default (auto-selected from live Orca) |
|---|---|---|
| `default_guest` | Automatic outside-family guest for **Ask** and default **Debate**. | First available family outside host (`inherit`) |
| `researcher` | Lead external analyst in **Research** Stage 1. | Strongest available family outside host (`inherit`) |
| `critic` | Adversarial red-teamer in **Research** Stage 2 and **Debate** critiques. | Distinct family from host and `researcher` when 3+ families exist (`inherit`) |
| `chair` | Synthesizer in **Research** (`host` by default, or dedicated seat) and `/orca-council challenge`. | `host` for synthesis; unused third family for `challenge` (`inherit`) |

You can also inspect or configure any role from the terminal:

```bash
python3 skills/orca-council/scripts/council.py discover
python3 skills/orca-council/scripts/council.py config show
python3 skills/orca-council/scripts/council.py config set --role default_guest --agent codex --model gpt-6.2-sol --effort medium
python3 skills/orca-council/scripts/council.py config set --role researcher --agent codex --model gpt-6.3-astra --effort inherit
python3 skills/orca-council/scripts/council.py config set --role critic --agent antigravity --model claude-opus-5-5 --effort inherit
python3 skills/orca-council/scripts/council.py config set --role chair --host
# Adjust only a role's reasoning effort later without changing its model:
python3 skills/orca-council/scripts/council.py config set --role researcher --effort max
# Exclude quota-limited third-party models from auto-selection (supports globs):
python3 skills/orca-council/scripts/council.py config set --disable-model "antigravity/claude-*"
```

## Slash commands and modes

| Command | Behavior |
|---|---|
| `/orca-council <question>` | Auto-pick the lowest mode that fits (**Ask**, **Debate**, or **Research**) and auto-select outside-family seats. No `<seat>` required. |
| `/orca-council ask <question>` | Run a blind one-round second opinion on an auto-selected outside-family guest (optional `with <agent\|model\|family>` override). |
| `/orca-council debate <topic>` | Multi-round adversarial debate or structured critique continuing the same Orca worker. |
| `/orca-council research <question>` | Dynamic task-driven multi-angle research pipeline (`N` parallel blind tracks distributed round-robin across models, direct Chair synthesis; opt-in `critique=on`). |
| `/orca-council live ...` | Keep every council worker tab open in Orca (`--keep-open`). |
| `/orca-council challenge <claim>` | Run one blind read-only tie-break or claim check on an unused family. |
| `/orca-council route` | Return a concise routing brief without launching any worker. |
| `/orca-council setup` | Configure each role's model and reasoning effort individually from live Orca providers. |

The three modes live in:

1. **Ask** ([skills/orca-council/SKILL.md](skills/orca-council/SKILL.md)): automatic outside-family blind second opinion.
2. **Debate** ([skills/orca-council/modes/debate.md](skills/orca-council/modes/debate.md)): multi-round open debate (cap 3) or structured critique (cap 5) reusing the same Orca worker via `orca orchestration send`.
3. **Research** ([skills/orca-council/modes/research.md](skills/orca-council/modes/research.md)): dynamic task breakdown into `N` distinct angles (reusing models round-robin when `N > families`), parallel blind investigation, and direct Chair synthesis into a Decision Brief (with opt-in `critique=on` when adversarial cross-critique is wanted).

## How it works

Every council run coordinates three pieces: your host session, `council.py`, and Orca orchestration.

```mermaid
flowchart LR
  User["You in Orca chat"] --> Host["Host (decompose N angles, plan)"]
  Host --> Helper["council.py (roles, plan, run, snapshot)"]
  Helper -->|"--agent --model --effort"| Orca["orca orchestration worker-start"]
  Orca -->|"parallel-start (blind, file-first)"| W1["Slot 1 (Angle A)"]
  Orca -->|"parallel-start (blind, file-first)"| W2["Slot 2 (Angle B)"]
  Orca -->|"round-robin across families"| W3["Slot N (Angle N)"]
  W1 --> Synth["Chair Synthesis & Decision Brief (opt-in critique=on)"]
  W2 --> Synth
  W3 --> Synth
  Synth --> User
```

1. **Resolve live cross-family seats and dynamic slots.** The host runs `council.py roles` (or `council.py plan --slots N --max-extra-dispatches 2` / `--preset deep-research` in Research). The script queries `orca agent installed --json` and `orca agent models --json`, loads `~/.agents/orca-council.json` strictly (honoring `disabled_models` and `disabled_families`), distributes `N` task-driven slots round-robin across available families (cleanly reusing models when `N > available_families`), validates optional Stage 0 lenses (`--brief-file` or declarative named presets via `council.py presets` / `--preset <name>`), computes a staged launch budget reserving mandatory stages separately from `optional_reserve`, and returns exact `--agent`, `--model`, and `--effort` flags plus a guaranteed-feasible quorum.
2. **Persist run state and execute dynamically.**
   - In **Ask**, the host launches one auto-selected outside-family guest with a blind brief, finishes its own analysis while the guest runs, verifies checkable claims, and compares both positions.
   - In **Debate**, follow-up rounds go to the exact same worker through `orca orchestration send --to dispatch:<id>`, citing concrete evidence for every accepted or rejected point.
   - In **Research**, the host creates an isolated Orca Run (`orca orchestration run-create`), breaks the question into `N` distinct angles with a falsifiable Decision Predicate (using a named preset like `deep-research`, `architecture-tradeoff`, `vendor-compare`, or `postmortem`, or custom lenses with optional per-lens `effort` across `tracks`, `panel`, `thesis`, `hypotheses`, or `hybrid` topologies), runs one-step `council.py run init --max-extra-dispatches <N>` + `stage1 prepare [--only-pending]` to render blind file-first briefs, ingests receipts atomically with idempotent budget tracking (`council.py run ingest-receipts --stage stage1|stage2|stage4|audit|challenge`), validates memo artifacts on disk (`council.py validate-memo` / `run status`), builds a deterministic post-Stage-1 claim/question digest without mutating `state.json` (`council.py digest --run-dir <run_dir>`), optionally runs one bounded anonymous single-crux check (`council.py challenge prepare`), and writes a durable operator-first Decision Brief (`<run_dir>/decision-brief.md`) alongside an append-only `decisions.tsv` trail (with optional outside-family Trail+Brief Audit via `council.py audit prepare` or full opt-in critique via `critique=on`).
3. **Keep every turn advisory, recoverable, and verified.** When inside a Git repo, `council.py snapshot` records pre- and post-round fingerprints to verify zero project files changed; outside a Git repo it returns a clean no-op. Attempt-scoped memo paths, memo-contract stub filtering (excluding stubs and failed/quota-blocked/unknown starts from quorum), overdue side-effect budgets (`stuck_after_sec`), idempotent `council.py run resume` (reusing `COMPLETE` memos, blocking unsafe slots with explicit required actions, and emitting commands only for safe pending dispatches), `council.py run replan` for user-approved mid-run seat changes, and persisted `orca_run_id` / `task_id` / `dispatch_id` / `decisions.tsv` records enable clean compaction recovery without silent provider switching or unsafe retries on `unverifiable` liveness.

## Examples

### 1. First-time per-role setup

Run once in any Orca chat, or whenever you sign in to a new provider:

```text
/setup-orca-council
```

What happens:

1. `council.py discover` lists every signed-in agent, model, vendor family, and exact supported effort levels, plus any signed-out agent.
2. For each role (`default_guest`, `researcher`, `critic`, `chair`), you choose a model (or `host` for `chair`) and pick either `inherit` (the default, matching your current session's reasoning effort) or a fixed level from the exact efforts that model supports.
3. Every role is validated against live Orca models and saved independently to `~/.agents/orca-council.json`.

### 2. Automatic blind second opinion (Ask, no seat required)

Just ask directly without naming a model or agent:

```text
/orca-council Should we switch our analytics store from Postgres to ClickHouse at 20M events/day?
```

Or override the guest when you want a specific seat:

```text
/orca-council ask with codex
Check why the webhook retry loop drops duplicate events in src/webhooks/queue.ts.
```

What happens: `council.py roles` automatically picks an outside-family guest (`default_guest`), runs a blind read-only Orca worker while the host forms its own view, checks verifiable claims, and reports agreements, disagreements, verified facts, and a recommendation.

### 3. Dynamic Research council on a complex decision

Ask an open-ended research or investment question:

```text
/orca-council research Should we buy gold under the current economic climate?
```

What happens dynamically:

1. **Stage 0 (Decompose dynamic angles, plan, and initialize -- zero-approval default):** the host breaks the task into the number of distinct angles it needs (e.g. 4 angles), states sensible default assumptions in 1-2 lines alongside the Workflow Plan from `council.py plan --topology hybrid --depth standard --slots 4`, initializes `<run_dir>/state.json`, and launches Stage 1 immediately without pausing for approval:
   - **Stage 1 (Parallel tracks, blind, file-first, round-robin across available models):**
     - Slot 1 (`openai`, e.g. `codex / gpt-6.3-astra`): real yields (10Y TIPS), Fed policy trajectory, inflation expectations, and USD trend.
     - Slot 2 (`google`, e.g. `antigravity / gemini-4-neon`, host blind): central bank reserve buying and geopolitical risk premia.
     - Slot 3 (`openai`, e.g. `codex / gpt-6.3-astra`): bear case, historical drawdowns in rising-real-yield regimes, and crowding risk.
     - Slot 4 (`google`, e.g. `antigravity / gemini-4-neon`, fresh worker): opportunity cost and sizing vs T-bills, TIPS, and equities.
   - **Stage 2 (Direct Chair synthesis):** joins all tracks directly into a structured Decision Brief with crux-based disagreements, conditional allocation rules, risks, and falsification triggers (no separate critique or verification stage unless you explicitly pass `critique=on`).

### 4. Multi-round Debate or formal critique

Continue from an Ask or start a stress-test directly:

```text
Push back on its second point about real yields and go back and forth until you two agree.
```

```text
/orca-council debate
Tear apart this Q3 pricing proposal in docs/pricing-rfc.md before the exec review. rounds=4
```

What happens: each follow-up continues the exact same Orca worker via `orca orchestration send --to dispatch:<id>`. Formal critiques validate structured JSON findings via `council.py validate-review` and stop at `APPROVED` or the round cap.

### 5. Watch council workers live inside Orca

Add `live` to keep every worker tab open in Orca:

```text
/orca-council live research Should we buy gold under the current economic climate?
```

What happens: every `worker-start` includes `--keep-open` and updates the workspace card comment at stage boundaries so you can read each model's full tab live inside Orca.

### 6. Break a deadlock or check a shared assumption (Challenge)

```text
/orca-council challenge
Test whether our shared assumption that central bank gold buying stays above 800 tonnes/year holds if USD real yields climb 100 bps.
```

What happens: the host sends an anonymous read-only brief (`Position A` / `Position B` or `Claim under check`, with no model names) to an unused family (`challenge` seat) and reports its assessment alongside the evidence.

### 7. Quick routing recommendation

```text
/orca-council route
```

What happens: the host recommends the right mode (**Ask**, **Debate**, or **Research**), suggested tracks, and seats in under 200 words before starting any worker.

## Repository layout

```text
orca-llm-council/
├── scripts/
│   ├── eval_digest_pilot.py
│   ├── install.sh
│   └── validate.py
├── skills/
│   ├── orca-council/
│   │   ├── SKILL.md
│   │   ├── modes/
│   │   │   ├── debate.md
│   │   │   └── research.md
│   │   ├── presets/
│   │   │   ├── architecture-tradeoff.json
│   │   │   ├── deep-research.json
│   │   │   ├── postmortem.json
│   │   │   └── vendor-compare.json
│   │   ├── scripts/
│   │   │   └── council.py
│   │   └── tests/
│   │       └── test_council.py
│   └── setup-orca-council/
│       └── SKILL.md
└── .github/workflows/validate.yml
```

## Development and verification

Run the validator, unit test suite, and offline 10-case digest pilot:

```bash
python3 scripts/validate.py
python3 scripts/eval_digest_pilot.py
```

## Acknowledgments

Cross-family blind review principles, structured critique schemas, and anti-anchoring rules are adapted from [`chaseai-yt/council`](https://github.com/chaseai-yt/council). The Orca-native multi-AI council concept is inspired by [`diqibadao/ai-council`](https://github.com/diqibadao/ai-council).

## License

MIT. See [LICENSE](LICENSE).
