# Research

Dynamic, host-designed multi-model research and decision council. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Use **Research** for complex, open-ended, or high-stakes questions where one model answering in one pass is too shallow or biased: investing and macro analysis, business strategy, market and vendor comparisons, policy or risk assessments, and major technical architecture decisions.

Unlike a fixed template, **the host dynamically breaks down the question, designs only the stages this task earns, and automatically assigns available cross-family seats and roles.**

## Stage 0: Frame and auto-generate the workflow

1. **Resolve available cross-family seats** from live Orca models and saved per-role preferences:

   ```text
   python3 HELPER roles --host-agent <agent> --host-model <model> [--host-effort <current_effort>]
   ```

   Inspect `researcher`, `critic`, `chair`, `challenge`, and `panel` (every seat already carries exact `worker_flags` and `family`).

2. **Check whether missing user constraints change the answer.**
   - If critical personal context is missing (for example, on `"should we buy gold?"`: time horizon, inflation hedge vs return goal, currency or portfolio share), ask **one compact batch** of at most 2 to 3 high-impact questions with sensible defaults so the user can reply "use defaults" or adjust in seconds.
   - If the question is already self-contained (or the user asked to run autonomously with defaults), state your assumptions in 2 lines and proceed without blocking.

3. **Decompose the question and pick the fan-out shape.** Choose whichever decomposition fits the problem best (or honor user override `style=panel|tracks|hybrid`):
   - **Specialized research tracks (`tracks`):** best when the question spans distinct evidence domains that benefit from focused deep dives (for example, macro/real yields vs central-bank/geopolitical demand vs bear case/opportunity cost). Split into 2 to 4 disjoint, non-overlapping tracks so workers do not duplicate the same shallow overview.
   - **Parallel blind panel (`panel`):** best when judgment, framing, or competing strategic recommendations matter more than broad evidence coverage. Every panelist receives the exact same blind brief and researches the full question independently without anchoring.
   - **Hybrid (`hybrid`):** disjoint evidence tracks in Stage 1, followed by a full-picture adversarial red-team across all memos in Stage 2.

4. **Auto-generate the stages needed.** Include only the stages that earn their tokens for this question:
   - **Stage 1: Parallel Investigation (always runs).** Fan out workers across distinct model families in one shell command using Orca's parallel-start pattern (`ORCA skills get orchestration --reference parallel-start`).
   - **Stage 2: Anonymous Cross-Critique / Red-Team (auto-on for contentious, high-stakes, prediction, or investment questions; skip for straightforward factual aggregation, or override with `critique=on|off`).** Anonymize Stage 1 outputs as `Memo A`, `Memo B`, `Memo C` (strip all model and agent names) and dispatch `critic` (or cross-critique across distinct families) to attack stale figures, hidden assumptions, missing counter-evidence, and logical leaps.
   - **Stage 3: Targeted Follow-up (conditional, max 1 round).** Spawn only if Stage 2 uncovers a load-bearing factual contradiction or missing data point that one focused lookup can settle.
   - **Stage 4: Verified Chair Synthesis (always runs).** `chair` (`host` by default, or the configured `chair` seat) verifies load-bearing numbers and dates, refuses to wash out real disagreements, and produces the final **Decision Brief**.

5. **Auto-assign roles and print the generated plan.** Match each track or stage to the strongest available seat while maximizing model-family diversity:
   - Assign lead evidence tracks across `panel` seats (starting with `researcher` and distinct-family panel seats, plus `host` doing its own track or parallel take if desired).
   - Assign Stage 2 red-teaming to `critic` from a family that did not author the primary memo it critiques (when 2+ outside families exist).
   - Assign Stage 4 synthesis to `chair`.
   - Print a concise 5 to 8 line **Workflow Plan** table showing the generated tracks, stages, and `(role -> agent / model / effort / family)` before dispatching Stage 1.

## Executing the generated stages

### Stage 1: Parallel blind fan-out

- Capture an optional pre-round snapshot (`HELPER snapshot`) if working inside a Git repo.
- Write one self-contained brief file per worker under `~/.agents/orca-council/runs/<run-id>/` (`track-1.md`, `track-2.md`, ...). Every brief specifies:
  - the overall question and user constraints;
  - that worker's specific track or full-panel scope (and what other tracks cover, so tracks stay disjoint without sharing conclusions);
  - requirement to cite concrete dates, figures, and sources, and label verified facts vs estimates vs assumptions;
  - requirement to name **what evidence would falsify its conclusion**;
  - read-only advisory boundary ("Do not create, edit, or delete project files").
- Start up to 4 independent workers in parallel in one shell command per `ORCA skills get orchestration --reference parallel-start`, using each seat's `worker_flags` (add `--keep-open` when `/orca-council live` is active).
- If the host owns a track or parallel take, finish it before reading the workers' replies. End your turn so Orca wakes you as workers finish.

### Stage 2: Anonymous cross-critique (when included)

- Save each Stage 1 output cleanly and strip all model, agent, and provider names, labeling them `Memo A`, `Memo B`, `Memo C`.
- Write `<run_dir>/critique-brief.md` giving `critic` all anonymized memos and asking for structured JSON findings (`verdict`, `summary`, `findings` with `id`, `severity`, `target`, `evidence`, `suggestion`, `coverage`, `limitations`) targeting:
  - factual errors, outdated dates, or cherry-picked baselines;
  - unstated assumptions or regime shifts;
  - missing risks, opportunity costs, or counter-evidence;
  - the single strongest insight from each memo worth preserving.
- Launch `critic` read-only and validate its output with `HELPER validate-review`.
- For very high-stakes questions (or when the user asks for `full-peer-review`), you may also send each panelist the *other* anonymized memos in parallel via `orca orchestration send` for a 1-round peer critique.

### Stage 3: Targeted follow-up (conditional, cap 1 round)

Run only when Stage 2 identifies a specific, checkable contradiction or missing fact that materially shifts the conclusion (for example, conflicting numbers for current 10-year TIPS real yields or central bank gold tonnage). Check it directly via search/tools yourself, or send one narrow verification question to the relevant worker via `orca orchestration send`. Never open an unbounded loop.

### Stage 4: Chair synthesis and Decision Brief

If `chair` is `host`, synthesize directly; if `chair` is a dedicated configured model, dispatch one final read-only synthesis worker with all anonymized Stage 1 memos, Stage 2 critique findings, and verified facts, then verify its citations yourself before presenting.

Deliver one structured **Decision Brief**:

1. **Recommendation / Verdict:** direct, conditional answer tied to the user's constraints (never vague hedging).
2. **Workflow run:** one-line ledger of tracks, stages executed, and `(agent / model / effort)` per seat.
3. **Where the council agrees:** high-confidence points supported across multiple model families.
4. **Where the council disagrees:** each genuine analytical fault line with the strongest case for each side (never averaged into mush).
5. **Evidence audit:** concise table of load-bearing claims and numbers, marked `Verified`, `Disputed`, or `Unverified` with dates/sources.
6. **Key risks and falsification triggers:** concrete observable conditions that would flip the recommendation.
7. **Suggested next steps:** bounded, practical actions (and any remaining user-only decision).

## Worked example: `"should we buy gold under current economic climate"`

1. **Frame (Stage 0):** Host asks one quick batch (or applies stated defaults: 3 to 5 year horizon, USD investor, portfolio hedge vs pure return). Host chooses **Hybrid** (`tracks` + anonymous red-team) and generates 3 stages:
   - **Stage 1 (Parallel tracks, blind):**
     - Track 1 (`researcher`, e.g. `codex / gpt-6.3-astra / xhigh`, `openai`): Macro regime, real yields (10Y TIPS), Fed policy trajectory, inflation expectations, and USD trend.
     - Track 2 (`host`, e.g. `antigravity / gemini-4-neon`, `google`): Central bank reserve buying, geopolitical risk premia, ETF flows, and physical supply/demand.
     - Track 3 (`critic`, e.g. `antigravity / claude-opus-5-5 / high`, `anthropic`): Bear case, historical valuation multiples, drawdown risk, and opportunity cost vs T-bills, TIPS, and equities.
   - **Stage 2 (Anonymous red-team):** Strip model names (`Memo A`, `Memo B`, `Memo C`). `critic` (or cross-family peer review) challenges each memo for stale dates, base-rate neglect, and hidden macro assumptions.
   - **Stage 3 (Chair synthesis):** Verify load-bearing yields, gold price/date, and central bank figures; deliver the Decision Brief with conditional allocation guidance and concrete falsification triggers (for example, what happens if real yields rise above X% or central bank purchases slow).
