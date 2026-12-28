# Orca LLM Council

Run a general-purpose, cross-family LLM council directly on [Orca](https://orca.dev) orchestration. This repository packages two Agent Skills that work as slash commands inside Orca and its agent CLIs: `/orca-council` and `/setup-orca-council`.

Orca LLM Council is designed for inquiry, research, critique, and decision-making across any domain (investing, business strategy, product analysis, architecture trade-offs, writing, and debugging diagnosis). It stays read-only and advisory rather than acting as a coding build runner.

## Why Orca-native orchestration

Rather than wrapping raw CLI subprocesses or running a separate browser panel, Orca LLM Council uses Orca's native orchestration engine (`orca orchestration worker-start`, `send`, and `worker-read`) and live model catalog (`orca agent installed` and `orca agent models`).

- **Every signed-in Orca provider works.** Live discovery reads every installed agent, model ID, and exact list of supported reasoning efforts directly from Orca.
- **Model-family separation works even inside multi-family agents.** Each seat is tracked as `(agent, model, effort, family)`. If `antigravity` exposes both `gemini-*` and `claude-*`, Orca LLM Council treats them as separate vendor families (`google` and `anthropic`).
- **Automatic outside-family guest selection.** Running `/orca-council <question>` never requires a `<seat>` argument. If you switch host agents (for example from Antigravity to Codex), `council.py` automatically swaps in a guest outside your current host family.
- **Distributed multi-family Research workflows.** For complex open-ended questions, the host frames one clean neutral Stage 0 question and passes it to a fresh flagship planner worker for every active model family; each family generates its own topic planner JSON and immediately follows its own lower-tier research pipeline without waiting on sibling families, converging at flagship Chair synthesis.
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
# Override (or clear) the one-level-lower Stage 1 research model for any family:
python3 skills/orca-council/scripts/council.py config set --research-model google --agent antigravity --model gemini-helium --effort inherit
python3 skills/orca-council/scripts/council.py config set --research-model openai --agent codex --model gpt-6.2-sol --effort inherit
# Exclude quota-limited third-party models from auto-selection (supports globs):
python3 skills/orca-council/scripts/council.py config set --disable-model "antigravity/claude-*"
```

## Slash commands and modes

| Command | Behavior |
|---|---|
| `/orca-council <question>` | Auto-pick the lowest mode that fits (**Ask**, **Debate**, or **Research**) and auto-select outside-family seats. No `<seat>` required. |
| `/orca-council ask <question>` | Run a blind one-round second opinion on an auto-selected outside-family guest (optional `with <agent\|model\|family>` override). |
| `/orca-council debate <topic>` | Multi-round adversarial debate or structured critique continuing the same Orca worker. |
| `/orca-council research <question>` | Multi-family pipelined research: host frames one clean Stage 0 question, every active family spawns a fresh flagship planner worker to generate its own topic planner JSON and immediately runs its own one-level-lower research workers, converging at flagship Chair synthesis (opt-in `critique=on`, `--preset`, or `--decompose host`). |
| `/orca-council live ...` | Keep every council worker tab open in Orca (`--keep-open`). |
| `/orca-council challenge <claim>` | Run one blind read-only tie-break or claim check on an unused family. |
| `/orca-council route` | Return a concise routing brief without launching any worker. |
| `/orca-council setup` | Configure each role's model and reasoning effort individually from live Orca providers. |

The three modes live in:

1. **Ask** ([skills/orca-council/SKILL.md](skills/orca-council/SKILL.md)): automatic outside-family blind second opinion.
2. **Debate** ([skills/orca-council/modes/debate.md](skills/orca-council/modes/debate.md)): multi-round open debate (cap 3) or structured critique (cap 5) reusing the same Orca worker via `orca orchestration send`.
3. **Research** ([skills/orca-council/modes/research.md](skills/orca-council/modes/research.md)): host frames one clean neutral Stage 0 question; every active vendor family spawns a fresh flagship planner worker that generates its own topic planner JSON (`n` topics for its `n` slots); as soon as each family's planner finishes, that family immediately launches its own one-level-lower Stage 1 research workers (no global Stage 0.5 barrier); and all family pipelines converge at flagship Chair synthesis (with `--preset`, `--decompose host`, `--research-tier flagship`, and `critique=on` as optional overrides).

## How it works

Every council run coordinates three pieces: your host session, `council.py`, and Orca orchestration.

```mermaid
flowchart LR
  User["You in Orca chat"] --> Host["Host (one clean neutral question)"]
  Host --> P1["Family A Flagship (plan n topics)"]
  Host --> P2["Family B Flagship (plan n topics)"]
  P1 --> W1["Family A Lower-Tier (n parallel slots)"]
  P2 --> W2["Family B Lower-Tier (n parallel slots)"]
  W1 --> Synth["Flagship Chair Synthesis & Decision Brief"]
  W2 --> Synth
  Synth --> User
```

1. **Resolve live cross-family seats, planners, and lower-tier researchers.** The host runs `council.py roles` (or `council.py plan --slots-per-family 3 --max-extra-dispatches 2` / `--preset deep-research` in Research). The script queries `orca agent installed --json` and `orca agent models --json`, loads `~/.agents/orca-council.json` strictly (honoring `disabled_models`, `disabled_families`, and per-family `research_models` overrides), pairs each active family's flagship planner with its one-level-lower Stage 1 research model (`opus -> sonnet`, `neon -> helium`, `astra -> sol/mini`), computes a staged launch budget reserving planners and mandatory stages separately from `optional_reserve`, and returns exact `--agent`, `--model`, and `--effort` flags plus a guaranteed-feasible quorum.
2. **Persist run state and execute dynamically.**
   - In **Ask**, the host launches one auto-selected outside-family guest with a blind brief, finishes its own analysis while the guest runs, verifies checkable claims, and compares both positions.
   - In **Debate**, follow-up rounds go to the exact same worker through `orca orchestration send --to dispatch:<id>`, citing concrete evidence for every accepted or rejected point.
   - In **Research**, the host creates an isolated Orca Run (`orca orchestration run-create`), writes one clean neutral Stage 0 question with constraints/assumptions and a falsifiable Decision Predicate into immutable `stage0-brief.json`, runs `council.py run init` + `decompose prepare` to pass `stage0-brief.json` directly to a fresh flagship planner worker for **every** active model family (including a fresh worker for the host family) so each family authors both its own `decompose/brief-planner-<family>.md` and `decompose/topics-planner-<family>.json`, and then advances each family independently as its planner finishes (`decompose apply` -> `stage1 prepare --only-pending` -> launch that family's lower-tier Stage 1 research workers, with no global Stage 0.5 barrier). Receipts are ingested atomically (`council.py run ingest-receipts --stage decompose|stage1|stage2|stage4|audit|challenge`), memos are validated on disk (`council.py validate-memo` / `run status`), digested (`council.py digest --run-dir <run_dir>`), optionally spot-checked with one bounded anonymous single-crux check (`council.py challenge prepare`), and synthesized into a durable operator-first Decision Brief (`<run_dir>/decision-brief.md`) alongside an append-only `decisions.tsv` trail (with optional outside-family Trail+Brief Audit via `council.py audit prepare` or full opt-in critique via `critique=on`). Use `--preset <name>` or `--decompose host` anytime you prefer fixed host-designed lenses.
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

1. **Stage 0 (Host frames ONE clean question into `stage0-brief.json` and initializes -- zero-approval default):** the host frames a single neutral question with 3 concise working assumptions, creates an isolated Orca Run, and runs `council.py run init --topology hybrid --depth standard --slots-per-family 3` (default: 2 active families -> 6 concurrent slots total), writing immutable `<run_dir>/stage0-brief.json`.
2. **Stage 0.5 -> Stage 1 (Pipelined per-family topic planning and lower-tier research -- no global barrier):** `stage0-brief.json` is fed into a fresh flagship planner worker for every active family (including a fresh worker for the host family; host never generates `brief-planner-*.md` or `topics-planner-*.json` inline):
   - `planner-openai` (`codex / gpt-6.3-astra` worker) -> reads `stage0-brief.json`, authors `decompose/brief-planner-openai.md` and `decompose/topics-planner-openai.json` for `slot-1`, `slot-3`, `slot-5`, which immediately launch on `codex / gpt-6.2-sol` as soon as `planner-openai` finishes.
   - `planner-google` (`antigravity / gemini-4-neon` fresh worker) -> reads `stage0-brief.json`, authors `decompose/brief-planner-google.md` and `decompose/topics-planner-google.json` for `slot-2`, `slot-4`, `slot-6`, which immediately launch on `antigravity / gemini-helium` as soon as `planner-google` finishes.
   - Each researcher opens their memo with the key finding from their angle and what it means for your decision. They back it with sourced claims, answer the shared questions, and explain what could change their finding or resolve a gap.
3. **Stage 2 (Direct flagship Chair synthesis).** `council.py chair prepare` generates the Chair synthesis brief with the canonical format rules, accepted memos, and coverage gaps. The Chair opens the Decision Brief with a recommendation for your situation and the best next step. The brief explains which findings support that choice, the main trade-off, and what would change the advice. If decisive evidence is missing, it identifies the check that could settle the question. Full peer critique is opt-in via `critique=on`.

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
