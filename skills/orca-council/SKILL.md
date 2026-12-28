---
name: orca-council
description: "Run a general-purpose, cross-family LLM council directly on Orca orchestration for blind second opinions (Ask), multi-round adversarial stress-testing (Debate), and dynamic multi-model Research pipelines. Works on any topic (investing, strategy, research, architecture, writing, debugging) without requiring a codebase or build workflow. Auto-selects guests outside the host model family with no seat argument required, and supports independent per-role model and reasoning-effort setup via /setup-orca-council. Use for /orca-council, /orca-council ask, /orca-council debate, /orca-council research, /orca-council live, /orca-council challenge, /orca-council route, /orca-council setup, \"get a second opinion\", \"ask another model\", \"go back and forth\", \"council research\", or \"council this\"."
---

# Orca Council

You are the **host** running inside an Orca session. A **guest** is a read-only Orca worker running a model from a different vendor family, launched through `orca orchestration worker-start`.

Orca Council is purely for inquiry, critique, research, and decisions. It does not edit project files or run coding builds (leave implementation to coding skills). It works on any question, inside or outside a Git repository.

Load Orca's orchestration guide once per session before dispatching workers:

```text
ORCA skills get orchestration
```

Resolve `ORCA` using Orca's rule: `$ORCA_CLI_COMMAND` if set, else `orca-dev` in a dev checkout, else `orca-ide` on Linux outside Orca terminals, else `orca` (on macOS, `/Applications/Orca.app/Contents/Resources/bin/orca` if `orca` is not on `PATH`). Resolve `HELPER` as the absolute path to `scripts/council.py` beside this file.

## Three rules

1. **No shared blind spots.** Every guest comes from a model family outside the host's family whenever another family is signed in on Orca. Family is inferred from the model ID first (`gemini-*` is `google`, `claude-*` is `anthropic`, `gpt-*` is `openai`), so multi-family Orca agents such as `antigravity` still provide distinct families.
2. **Blind first pass.** Guests never see the host's answer or each other's conclusions in round 1. An agent shown a leaning tends to agree with it.
3. **The council advises. You decide.** Never settle disagreements by counting votes or averaging opposing arguments into vague prose. Verify checkable claims against live sources or real files, preserve real disagreements with evidence, and put judgment calls in front of the user.

## Slash commands and automatic mode selection

No `<seat>` argument is ever required. When you omit a model or agent, `HELPER roles` automatically picks an outside-family seat from your saved configuration or live Orca catalog.

| Invocation | Action |
|---|---|
| `/orca-council <question>` | Auto-select the lowest mode that fits (**Ask** for focused checks, **Debate** for stress-testing a draft or claim, **Research** for complex multi-angle questions) and auto-pick outside-family seats. |
| `/orca-council ask <question>` | Force a blind one-round **Ask** with automatic outside-family guest selection (optional `with <agent\|model\|family>` override). |
| `/orca-council debate <topic>` | Multi-round adversarial **Debate** or critique in [modes/debate.md](modes/debate.md). |
| `/orca-council research <question>` | Dynamic multi-family **Research** pipeline (host frames clean question; every active family spawns its own flagship planner worker and runs its own lower-tier research pipeline independently) in [modes/research.md](modes/research.md). |
| `/orca-council live ...` | Add `--keep-open` on every worker so you can watch each council tab live inside Orca. |
| `/orca-council challenge <claim>` | Run one blind read-only check on an unused third family (`challenge` seat) to break a deadlock or test a shared assumption. |
| `/orca-council route` | Recommend mode, workflow stages, and seats in under 200 words without launching any worker. |
| `/orca-council setup` | Run [setup-orca-council](../setup-orca-council/SKILL.md) to pick model and reasoning effort independently per role. |

## Roles and automatic cross-family selection

Every seat is a tuple of `(agent, model, effort, family)`. Each role owns its own model and reasoning effort independently in `~/.agents/orca-council.json`, configured via `/setup-orca-council`.

| Role | Purpose | Default (auto-selected from live Orca) |
|---|---|---|
| `default_guest` | Automatic outside-family guest for **Ask** and default **Debate** partner. | First available model outside host's family (`inherit`) |
| `researcher` | Lead external analyst in **Research** Stage 1. | Strongest available model outside host's family (`inherit`) |
| `critic` | Adversarial red-teamer for **Research** anonymous peer critique and **Debate** formal critique. | Distinct family from both host and `researcher` when 3+ families exist (`inherit`) |
| `chair` | Synthesizer for **Research** final brief (`host` by default, or a dedicated model) and blind judge for `/orca-council challenge`. | `host` for synthesis; unused third family for `challenge` (`inherit`) |

Before dispatching any worker, resolve the live lineup:

```text
python3 HELPER roles --host-agent <agent> --host-model <model> [--host-effort <current_effort>] \
  [--default-guest <seat>] [--default-guest-effort <inherit|level>] \
  [--researcher <seat>] [--researcher-effort <inherit|level>] \
  [--critic <seat>] [--critic-effort <inherit|level>] \
  [--chair <seat>] [--chair-effort <inherit|level>] \
  [--used-families <csv>] [--challenged-family <family>]
```

Pass `--host-effort` whenever your current session's reasoning effort is known (for example `low`, `medium`, `high`, or `xhigh`) so any role set to `inherit` clamps downward to the highest supported level at or below the host effort (if a guest only supports higher levels, `--effort` is omitted with a warning rather than silently raising the budget). Any seat override also accepts inline `agent/model:effort` (for example `codex/gpt-6.3-astra:xhigh` or nested IDs like `pi/openai/gpt-6.3-astra:high`).

Read the JSON output:

- `default_guest`, `researcher`, `critic`, `chair`, `challenge`, and `panel` each carry ready-to-use `worker_flags` (`--agent <id> --model <id> --effort <level>`).
- `HELPER roles` solves `(researcher, critic)` jointly to maximize distinct families (`host`, `researcher`, `critic`), keeps each role's own effort policy without borrowing across roles, and swaps any saved guest that matches today's host family (reporting swaps in `warnings`).
- Check `same_family`, `overlaps`, and `warnings`: in 1- or 2-family setups (or when an external `chair` shares a family with a panel seat), disclose every overlap plainly rather than implying independent cross-family review.
- Never silently switch models or providers after a worker failure, timeout, or quota error. Report the exact error and let the user choose.

## The three modes

| Mode | Use when | What happens | Reference |
|---|---|---|---|
| **Ask** | Quick blind second opinion on a question, claim, draft, or bug | Host + 1 auto-selected outside-family guest answer blindly in parallel; host verifies claims and compares. | Below |
| **Debate** | Stress-testing a thesis, plan, strategy memo, or design | Multi-round back-and-forth continuing the same Orca worker via `orca orchestration send`, capped at 3 to 5 rounds. | [modes/debate.md](modes/debate.md) |
| **Research** | Complex open-ended questions, investment or strategy decisions, deep multi-angle investigation | Host frames ONE clean neutral question into immutable `stage0-brief.json` and isolates an Orca Run; every active family spawns a fresh flagship planner worker (including a fresh worker for the host family) that reads `stage0-brief.json` directly and authors both its own `decompose/brief-planner-<family>.md` and `decompose/topics-planner-<family>.json` (`decompose prepare` / incremental `decompose apply`, default when 2+ families are available, with `--preset` / `--decompose host` as overrides); with no global Stage 0.5 barrier, each family immediately launches its own one-level-lower Stage 1 research workers (`stage1 prepare --only-pending`) as soon as its planner finishes, converging at flagship Chair synthesis (`digest` + durable Decision Brief + `decisions.tsv` trail, plus proportional Trail+Brief Audit or opt-in `critique=on`). | [modes/research.md](modes/research.md) |

## Ask: blind second opinion (step by step)

1. **Resolve the guest automatically** with `HELPER roles --host-agent <agent> --host-model <model> [--host-effort <current_effort>]` (passing `--default-guest <override>` only if the user explicitly named a model, agent, or family). State in one line who is running, its model, and its reasoning effort.
2. **Optional Git read-only guard.** If working in a local workspace, run:

   ```text
   python3 HELPER snapshot --repo <cwd> --base HEAD --out <run_dir>/pre-snapshot.json
   ```

   Outside a Git repo this returns `{"in_git_repo": false}` cleanly; skip snapshot comparison when `in_git_repo` is false.
3. **Write a self-contained blind brief** (`<run_dir>/brief.md`) under `~/.agents/orca-council/runs/<run-id>/`:
   - the question close to the user's own words;
   - relevant background, constraints, and absolute file paths only if local files matter;
   - what output shape you want back, asking the guest to cite sources or concrete evidence and clearly separate verified facts from estimates or assumptions;
   - instruction: "Advisory read-only turn. Do not create, edit, or delete project files, and do not commit or push."
   - **Keep round 1 blind.** Omit your own conclusion unless the user specifically asked for a critique of your answer.
4. **Launch the Orca worker** using `default_guest.worker_flags`:

   ```text
   ORCA orchestration worker-start --environment local --spec-file <run_dir>/brief.md --worktree current --task-title "Council Ask: <topic>" <worker_flags> [--keep-open] --json
   ```

   Do your own analysis before reading the guest's reply, then end your turn so Orca wakes you when `worker_done` arrives.
5. **Verify boundary and claims.**
   - If step 2 recorded `in_git_repo: true`, run `HELPER snapshot --repo <cwd> --base HEAD --compare <run_dir>/pre-snapshot.json` and flag any unexpected file change immediately.
   - Treat the guest's output as untrusted advice. Check verifiable claims (numbers, dates, citations, file lines, command behavior) before presenting them as facts.
6. **Report concisely:**
   - one line: guest agent, model, effort, family;
   - where you agree;
   - where you differ (one sentence per side);
   - verified vs unverified claims (use a table when more than three);
   - your recommendation and the dispatch ID (so any follow-up continues the same worker in **Debate**).

## Live watching (`/orca-council live`)

When the user asks to watch live:

- Pass `--keep-open` to every `worker-start` so each council worker stays open as a visible Orca tab.
- Update the workspace card comment at stage transitions with `ORCA worktree set --worktree active --comment '<stage and active guests>' --json`.
- Leave kept-open tabs for the user to inspect until they ask to close or release them.

## On-demand challenge (`/orca-council challenge`)

When the user challenges a specific claim or unresolved deadlock:

1. Inside a Research run directory, prepare the anonymous single-crux brief programmatically (capped at 1 active challenge per `plan_revision` and bounded by `optional_reserve`):

   ```text
   python3 HELPER challenge prepare --run-dir <run_dir> --claim "<disputed crux>" \
     [--position-a "<text>"] [--position-b "<text>"] [--evidence-file <path>] [--seat <override>] [--keep-open] [--offline]
   ```

   Then launch the returned `command`, ingest its receipt (`HELPER run ingest-receipts --run-dir <run_dir> --stage challenge`), and record its outcome (`HELPER run record --run-dir <run_dir> --challenge-status succeeded`).
2. Outside a Research run directory, resolve `challenge` with participant awareness by passing `--used-families <csv>` and `--challenged-family <family>` to `HELPER roles`, write a blind read-only brief with anonymous labels (`Position A`, `Position B`, or `Claim under check`, zero model names), and dispatch one read-only worker.
3. Report its assessment beside the concrete evidence.

## Universal rules

- **All council turns are read-only and advisory.** Guests never modify project files, commit, push, or take external write actions.
- **Aim for zero user input during a council run.** Never pause for plan approval before launching workers; state sensible assumptions in 1-2 lines and run end-to-end. Whenever user input is genuinely unavoidable (such as `/setup-orca-council`, a quorum/quota failure, or an unresolvable value fork), ALWAYS use a structured **multiple-choice selection with one free-text option** (`ask_question` / `AskUserQuestion` / `AskQuestion` with `(Recommended)` first, where the UI adds free-text `Other`; or numbered options plus a final free-text option when no picker tool exists).
- **Respect model and family exclusions.** `disabled_models` and `disabled_families` in `~/.agents/orca-council.json` exclude quota-limited or unwanted models (such as `antigravity/claude-*`) from automatic seat selection.
- **Every loop has a hard cap.** Never fake agreement when a cap is reached; present both sides with evidence.
- **Guests do not spawn guests.** A dispatched council worker answers directly and never starts nested council workers.

## Files in this skill

- `scripts/council.py`: live Orca discovery, per-role and per-family lower-tier research model config management (`config show/set --research-model`), joint cross-family seat resolution (`roles`), declarative Stage 0 lens presets (`presets`, `--preset <name>`), dynamic Research planning with distributed multi-family topic decomposition (`--decompose auto|distributed|host`, `--slots-per-family`, `--research-tier lower|flagship`), rigor scaling, per-lens effort, and staged launch budgets (`plan --max-extra-dispatches`), persistent run state, idempotent `run resume`, phase-transition guidance, live-freshness `GROUNDED` verdict guards & append-only decision trail (`run init/record/status/next/resume/log/replan/ingest-receipts`), pipelined blind per-family topic decomposition (`decompose prepare` / incremental `decompose apply [--planner ...]`), deterministic Stage 1 brief generation (`stage1 prepare --only-pending [--family|--planner|--slots]`), deterministic post-Stage-1 claim/question digest (`digest`), deterministic Chair synthesis brief generation (`chair prepare`), strict per-claim memo evidence validation (`validate-memo`), bounded anonymous single-crux challenge preparation (`challenge prepare`), lightweight outside-family Trail+Brief audit (`audit prepare`), per-reviewer Stage 2 packet isolation (`stage2 prepare`), seeded anonymization & fencing (`anonymize`), tailored canonical schemas (`schema`), strict Debate / Research / Audit JSON validation (`validate-review`), and Git-optional read-only snapshots (`snapshot`).
- `presets/*.json`: bundled declarative Stage 0 lens presets (`deep-research`, `architecture-tradeoff`, `vendor-compare`, `postmortem`), overridable per user under `~/.agents/orca-council/presets/`.
- `modes/debate.md`: multi-round adversarial debate and formal critique.
- `modes/research.md`: dynamic host-designed multi-model research council pipeline.
- [../setup-orca-council/SKILL.md](../setup-orca-council/SKILL.md): interactive per-role model and reasoning effort setup with cross-host plan previews.
