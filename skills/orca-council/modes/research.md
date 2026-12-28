# Research

Dynamic, multi-family research and decision council. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Use **Research** for complex, open-ended, or multi-faceted questions where breaking the problem into parallel angles produces far stronger coverage than one pass: investing and macro analysis, business strategy, market and vendor comparisons, policy or risk assessments, and major technical architecture decisions.

**Core rules:**
1. **Host frames only the Stage 0 clean question; every family plans via a fresh worker and runs its own pipeline independently.** By default when 2+ vendor families are available (and neither `--preset` nor pre-defined `lenses` are passed), Stage 0 frames **one clean, neutral question** (the host NEVER writes a topic planner JSON inline); **Stage 0.5 (`decompose`)** dispatches that clean question blindly to **a fresh flagship planner worker for every active model family** (including a fresh worker for the host's own family) so each family independently generates its own topic planner JSON (`n` topics for its `n` slots, default `3` per family, capped at `8` total); and **there is no global Stage 0.5 barrier** -- as soon as any family's planner worker finishes, the coordinator immediately validates and binds that family's topics (`decompose apply`) and launches that family's **one-level-lower Stage 1 research workers** (`stage1 prepare --only-pending`, e.g. `opus -> sonnet`, `neon -> helium`, `astra -> sol/mini`, overridable per family via `/setup-orca-council`) while sibling families continue planning or researching in parallel. All family pipelines converge at flagship Chair synthesis. Static config roles (`default_guest`, `researcher`, `critic`, `chair`) supply eligible seats and effort budgets -- never topic personas. Use `--preset <name>`, `--brief-file` with `lenses`, `--decompose host`, or `--research-tier flagship` whenever you explicitly want host-authored lenses or flagship Stage 1 investigators.
2. **Aim for model diversity first, allow clean reuse when needed.** Each active vendor family generates and investigates its own `n` slots (interleaved round-robin across families in plan order, pipelined per family at runtime so no fast family waits behind a slower family's planner). If two families independently select overlapping topics, keep both intact -- natural overlap is valuable cross-family validation rather than redundancy to erase.
3. **Proportional rigor: gates and artifacts, not "try harder".** Default Research stays fast (**Stage 0 Host Clean Question -> Per-Family Pipelined Flagship Planner Worker -> Per-Family Lower-Tier Parallel Research Workers -> Stage 2 Direct Flagship Chair Synthesis**, `critique=off`). Higher stakes, live-freshness requirements, or contradictions scale cleanly via structural memo validation, targeted single-claim spot-checks, or a lightweight outside-family **Trail + Brief Audit** (`audit prepare`), reserving full N-memo critique (`critique=on`) for explicit opt-in.
4. **Zero-input default, durable artifacts, and Orca lifecycle safety.** Never pause for plan approval before launching decomposition or Stage 1; state concise defaults and run. Persist every artifact inside `~/.agents/orca-council/runs/<run-id>/` (`state.json`, `plan.json`, `decisions.tsv`, `decompose/`, `stage1/`, `decision-brief.md` -- never `/tmp`), isolate every council run in its own Orca Run (`run-create` + `--run`), and never act on silence or `unverifiable` liveness without checking `worker-show`.

## Stage 0: Frame one clean question, isolate Orca Run, and initialize

1. **Classify the question on five axes, write one clean neutral question, and define a falsifiable Decision Predicate:**
   - **Question type:** factual aggregation, evaluative decision, forecast, design trade-off, or diagnostic.
   - **Stakes (`low|medium|high`):** one-way doors and high blast radius earn higher rigor gates (dated citations, falsifiers, optional Trail+Brief Audit).
   - **Evidence breadth:** pick `slots_per_family` (`1` to `4`, default `3`, total capped at `8` across active families) based on how many distinct angles each family should explore.
   - **Values dependence:** whether risk appetite, time horizon, or personal goals shift the answer.
   - **Freshness (`static|recent|live`):** whether live data (prices, rates, releases) is required; if `live` evidence is inaccessible, do not fake a `GROUNDED` verdict.
   - **Clean Question + Decision Predicate:** rewrite the user's request into one clean, neutral, self-contained question (zero host leaning), plus working assumptions, constraints, 2-3 shared decision questions (`Q1..Q3`), and a one-line Decision Predicate naming what settles the question, what evidence flips it, and what renders it `INCONCLUSIVE`.

   Pick the topology, depth, and slot count that fit the task (honoring explicit user overrides `style=tracks|panel|hybrid|thesis|hypotheses`, `depth=quick|standard|deep`, `slots=N`, `slots_per_family=N`, `decompose=auto|distributed|host`, `research_tier=lower|flagship`, `critique=on|off`, `audit=on|off`):

   | Question profile | Topology | Typical slots | Word ceiling / memo |
   |---|---|---|---|
   | Single narrow check | **Downgrade to Ask** (unless Research explicitly requested) | 1 guest + host | 400-600 words |
   | Multiple distinct areas / domains / subtopics | `tracks` (disjoint scopes + 2-3 shared decision questions) | 3 per family (6 total across 2 families) | 800-1200 words |
   | Framing or strategic judgment dominates | blind `panel` (identical neutral brief to all seats) | 2-3 total (`--decompose host`) | 800-1200 words |
   | Binary choice or user already leaning | `thesis` (paired thesis / antithesis + symmetric concession triggers) | 2 total | 800-1500 words |
   | Root cause, diagnosis, or forecast | `hypotheses` (3-5 competing hypotheses including "other") | 3 per family (6 total across 2 families) | 1000-1500 words |
   | High stakes + multiple domains + explicit bear/risk angle | `hybrid` (multi-family decomposed angles + shared decision questions) | 3 per family (6 total across 2 families) | 1000-1500 words |

2. **Choose decomposition mode (`distributed` default vs. host/preset override):**
   - **Default (`--decompose auto` -> `distributed` when 2+ families are available):** save the host's clean framing spec (`stakes`, `freshness`, `decision_predicate`, `constraints`, `assumptions`, `shared_questions` -- **no `lenses`**) as JSON and pass it via `--brief-file`. Each active family's flagship model will independently generate `n` topics for its own `n` slots in Stage 0.5, and each family's one-level-lower model will research those slots in Stage 1.
   - **Host-decomposed / preset override:** pass `--preset <name>` (`deep-research`, `architecture-tradeoff`, `vendor-compare`, `postmortem`, or a user override under `~/.agents/orca-council/presets/<name>.json`) or a `--brief-file` with explicit `lenses` (or `--decompose host`) to skip Stage 0.5 and bind lenses immediately. Pass `--research-tier lower` if you also want one-level-lower Stage 1 researchers with a preset or host-decomposed brief.

3. **Create a dedicated Orca Run and initialize persistent state in one step (no `/tmp`):**

   First isolate this council invocation in its own Orca Run so parallel starts never race on auto-created Runs or collide with earlier sessions:

   ```text
   ORCA orchestration run-create --environment local --objective "Council Research: <short topic>" --json
   ```

   Record the returned `runId` as `<orca_run_id>` and run inline plan + init directly into `<run_dir>` (`~/.agents/orca-council/runs/<YYYYMMDD-HHMM>-<slug>-<4hex>/`):

   ```text
   python3 HELPER run init --topic "<short-slug>" --question "<clean neutral question>" \
     --orca-run-id <orca_run_id> --host-agent <agent> --host-model <model> [--host-effort <current_effort>] \
     [--decompose <auto|distributed|host>] [--slots-per-family <N> | --slots <1-8>] \
     [--research-tier <lower|flagship>] \
     [--preset <deep-research|architecture-tradeoff|vendor-compare|postmortem>] \
     [--topology <tracks|panel|hybrid|thesis|hypotheses>] [--depth <quick|standard|deep>] \
     [--stakes <low|medium|high>] [--freshness <static|recent|live>] \
     [--critique off|on] [--max-extra-dispatches <N>] [--brief-file <stage0-question.json>]
   ```

   This atomically writes `state.json`, `plan.json`, `stage0-brief.json`, and the initial row of append-only `decisions.tsv`, resolving every family's flagship planner -> one-level-lower researcher pair (`plan.decomposition.planners`), scaling `quorum`, word budgets, `stuck_after_sec` (`quick` 180s, `standard` 360s, `deep` 720s), and the staged run-level launch budget (`plan.budget` and `state.budget`: `max_concurrent_starts: 6`, `reserved_by_stage` including `decompose` planners plus planned Stage 1, Stage 2, Chair, and recommended Audit dispatches, `projected_stage1_batches`, `planned_by_seat`, `optional_reserve` from `--max-extra-dispatches`, default `2`, and `total_cap`). Capture an optional Git snapshot (`HELPER snapshot --repo <cwd> --base HEAD --out <run_dir>/pre-snapshot.json`) when inside a Git repo.

4. **Proceed immediately without plan approval (zero-input default):**
   - Never pause to ask the user to approve the Research plan or answer clarifying questions before launching decomposition / Stage 1.
   - Pick sensible default assumptions for unspecified constraints (horizon, risk tolerance, currency), record them in `assumptions` / `decisions.tsv`, show the concise **Workflow Plan** table (`family`, `planner model`, `lower-tier research model`, `slots`) plus the staged launch budget line, and **proceed immediately to Stage 0.5** (or Stage 1 when using `--preset` / `--decompose host`). Express value-dependent forks as conditional rules in the final Decision Brief.
   - If user input is ever genuinely unavoidable (quorum breach or provider quota failure), always present a structured **multiple-choice selection with a free-text option** (`ask_question` / `AskUserQuestion` / `AskQuestion` with `(Recommended)` first, or numbered options plus a final free-text option).

## Stage 0.5 -> Stage 1 (Default when 2+ families): Pipelined Per-Family Topic Decomposition & Research

Skip Stage 0.5 only when `plan.decomposition.mode == "host"` (`--preset`, pre-defined `lenses`, `--decompose host`, or single-family setup).

1. **Generate minimal launch specs feeding immutable `stage0-brief.json` into every active family's flagship planner worker:**

   ```text
   python3 HELPER decompose prepare --run-dir <run_dir> [--only-pending] [--keep-open]
   ```

   `run init` always persists `<run_dir>/stage0-brief.json` as the immutable Stage 0 input (neutral question, topology/depth/stakes/freshness, constraints, working assumptions, Decision Predicate, and shared questions -- never overwritten with Stage 0.5 lenses). `decompose prepare` writes a minimal neutral launcher spec at `<run_dir>/decompose/launch-<planner_id>.md` pointing each family's flagship planner worker directly to `<run_dir>/stage0-brief.json` (including a fresh flagship worker for the host's own family -- the host session NEVER authors `brief-planner-*.md` or `topics-planner-*.json`). Each flagship planner reads `stage0-brief.json` directly, performs its own independent decomposition, and authors **both** `<run_dir>/decompose/brief-<planner_id>.md` (its family decomposition brief and Deletion Test rationale) **and** `<run_dir>/decompose/topics-<planner_id>.json` (matching `planner-topics`).

2. **Launch ALL family planner workers in parallel and ingest receipts:**
   - Launch all family planner worker commands (<= 6 at once) in one shell command, saving stdout/stderr to `<run_dir>/decompose/receipts/<planner_id>.out` and `.err`, then immediately ingest receipts:

     ```text
     python3 HELPER run ingest-receipts --run-dir <run_dir> --stage decompose
     ```

   - End your turn so Orca wakes you as each family planner reports `worker_done`.

3. **Advance each family independently on wake (no global Stage 0.5 barrier):**

   As soon as **any** family planner finishes and writes `<run_dir>/decompose/topics-<planner_id>.json` (`run next` returns `ready_for_decompose_apply`), do **NOT** wait for slower sibling family planners -- validate and launch THAT family's Stage 1 workflow immediately:

   ```text
   python3 HELPER decompose apply --run-dir <run_dir> [--planner <planner_id|family>] [--allow-partial]
   python3 HELPER stage1 prepare --run-dir <run_dir> --only-pending [--family <family>] [--keep-open]
   ```

   - `decompose apply` strictly validates every newly completed family planner's `topics-<planner_id>.json` (`extract_json_payload` + exact `topic_count` + unique slugs + substantive questions), records whether the planner authored its companion `decompose/brief-<planner_id>.md`, binds that family's topics directly to that family's Stage 1 slots (leaving still-running sibling planners untouched and keeping `stage0-brief.json` immutable so sibling planners stay blind, while disambiguating any cross-family slug collisions without mutating already-launched slots), applies optional per-lens downward effort clamping on each lower-tier research seat, updates `plan.json`, and advances to `decompose_done` once every active family is bound (never regressing `stage1_running`). Only use `--allow-partial` after user choice if a family planner failed or hit quota and you want to retire that planner, drop its un-planned slots, and proceed with the remaining families.
   - `stage1 prepare --only-pending` renders Stage 1 briefs and `worker-start` commands ONLY for newly bound pending slots whose family planner is already validated (reporting unready sibling slots under `awaiting_planner_slots` and skipping already-dispatched/completed slots). Launch that family's workers right away (keeping total concurrent launches <= 6) and ingest only those slots' receipts (`python3 HELPER run ingest-receipts --run-dir <run_dir> --stage stage1 --slots <ingest_slots>`).
   - Repeat on each subsequent planner wake until every family's pipeline is running; all family memos converge at Stage 2 Chair synthesis once Stage 1 quorum is met.

## Stage 1: Deterministic briefs, parallel lower-tier fan-out, and receipt ingestion

1. **Generate Stage 1 blind briefs and launch commands programmatically:**

   ```text
   python3 HELPER stage1 prepare --run-dir <run_dir> [--only-pending] [--family <family>] [--planner <planner_id>] [--slots <csv>] [--keep-open]
   ```

   In distributed mode, `stage1 prepare` is pipelined per family: as soon as at least one family's topics have been bound via `decompose apply`, it renders briefs and launch commands for that family's ready slots while listing still-planning families' slots under `awaiting_planner_slots` (refusing only if zero families have been applied yet, or if an explicit `--family`/`--planner` filter targets an unapplied family). Pass `--only-pending` whenever launching newly ready families mid-run or after a replan so already-dispatched slots or valid `COMPLETE` memos are untouched. This renders `<run_dir>/stage1/brief-<slot>.md` for every ready slot with:
   - Neutral question, as-of date, constraints, working assumptions, and Decision Predicate (omitting host leaning and sibling conclusions).
   - Assigned angle, method, exclusions, shared questions and depth word target. Follow the generated memo format for every investigator, including a host writing a blind memo.
   - **File-first transport & worker contract:** write the complete memo to exact `<memo_path>` before calling `worker_done --outcome succeeded --report-path <memo_path>`; report `--outcome succeeded` even when web access or a source is unavailable (documenting the gap in `## Gaps`, reserving `failed` only for inability to produce a memo); never call interactive user-question tools; treat the brief contract as the whole bar; never modify project files or spawn workers.
   - Exact parallel `worker-start` commands batched in groups of at most 6 (including `--environment local --run <orca_run_id> --worktree current <worker_flags>`).

   Each memo answers one angle. The Chair owns the recommendation across angles.

   | Memo section | What the Chair needs |
   |---|---|
   | Key finding | Start with `C1`. Put the finding and its practical implication in the first 18 words. Link supporting claim IDs and give one useful action or check if warranted. |
   | Evidence | Rank the remaining claims by importance. Label each claim, including `C1`, as `fact`, `estimate`, `assumption` or `judgment`. Cite dated sources beside facts and show how estimates or judgments follow. |
   | Shared answers | When questions are supplied, give one direct answer per ID, such as `- Q1: Switching costs more in year one (C2, C3).` Keep the answer and references within the first 35 words. Explain any unknown. |
   | Counter-case | Give the strongest objection and the observable result that would change the finding. |
   | Gaps | When evidence is missing, explain which conclusion it limits and the smallest check that could resolve it. |

2. **Launch external workers in parallel and ingest receipts immediately:**
   - Launch each batch (<= 6 workers at once) in one shell command per `ORCA skills get orchestration --reference parallel-start`, saving stdout/stderr to `<run_dir>/stage1/receipts/<slot>.out` and `.err` (never `mktemp`, never heredocs `<<`).
   - Immediately correlate receipts into `state.json` (pass `--slots <csv>` when launching in multiple batches so unlaunched batches are not marked `dispatch_unknown`):

     ```text
     python3 HELPER run ingest-receipts --run-dir <run_dir> --stage stage1 [--slots slot-1,slot-2,slot-3,slot-4]
     ```

   - Check `all_ok` and `warnings`. Any `missing` / `cutoff` receipt marks the slot `dispatch_unknown`, and any error receipt records `start_failed`, `failed_stage`, `retry_request`, and `next`. Inspect `ORCA orchestration worker-list --environment local --run <orca_run_id>` before acting; never start a duplicate worker blindly.
   - If a worker sends a mid-run `question` (`ask`), answer scope or formatting clarifications neutrally via `ORCA orchestration reply --id <message_id> --body '<clarification>'` without leaking host leaning or sibling conclusions.
   - If the host owns a slot (`is_host: true`), write its memo to `slots.<host_slot>.memo_path` **completely blind** before reading any worker reply. End your turn so Orca wakes you as workers report back.

## Side-effect monitoring, Orca safety, retries, replanning, and stand-down

- **Single wake-driven next-action check and disk verification (never self-reports):** On every wake and after compaction, run `run next` first to read the exact next phase transition, blockers, and terminal state:

  ```text
  python3 HELPER run next --run-dir <run_dir>
  ```

  When `terminal` is `true` (`completed`, `stopped`, or `aborted`), stop immediately and do not mutate run state or ingest late receipts. Run `python3 HELPER run status --run-dir <run_dir>` whenever you need the full per-slot breakdown (`COMPLETE`, `PARTIAL`, `STUB`, `MISSING`), `contract_gaps`, `live_grounding_warnings`, and `overdue_slots` past `stuck_after_sec`. Both commands share the same state-machine transition engine (`next_recommended_action` matches `run next`'s `action`). Run `python3 HELPER validate-memo --run-dir <run_dir> [--strict]` for a full contract breakdown. `STUB` excludes empty files, short error-only text, and extreme low-diversity repetition (`<12` unique words when `>=20` words) from quorum; moderate repetition grades `PARTIAL`. A memo grades `COMPLETE` only when it answers all shared questions (`Q1..Qn`), meets lexical substance thresholds, labels every numbered claim (`C1..`) with a type (`fact|estimate|assumption|judgment`), attaches a concrete source locator (URL, link, `file:line`, shorthand line citation, or named attribution, never a bare date or a placeholder like `Source: N/A`) to each `fact` claim unless that claim block marks itself unverified or inaccessible, names a rival explanation or falsifier, and under `freshness=live` supplies valid dated source locators without access gaps. Under `freshness=live`, memos that document missing web or source access remain quorum-eligible as `PARTIAL` (`live_freshness_access_gap`).
- **Judge laggards by side effects (never poll):** Never run watch scripts or poll `orchestration check` (Orca wakes you). On any wake -- especially once `quorum_met` is true and a slot appears in `overdue_slots` -- check `<memo_path>`, `ORCA orchestration worker-list --environment local --run <orca_run_id>`, `worker-show --dispatch <id>`, and `worker-read --dispatch <id>`:
  - Waiting on a `question` in your inbox is **not stuck** -- reply to it.
  - A valid memo already written on disk without `worker_done` is recovered file-first.
  - A `live` worker stalled past `stuck_after_sec` with no new progress gets at most one steer via `ORCA orchestration send --to dispatch:<id> --interrupt --subject 'Wrap up memo' --body '<concise wrap-up>'`.
- **Strict Orca lifecycle safety (`settled` vs `ended` vs `destroyed`):**
  - `stopReason: lost` or `liveness: unverifiable` **never proves exit** and **never authorizes** autonomous stop, abandon, retry, or duplicate start. Inspect `worker-show` and report the uncertainty if liveness remains `unverifiable`.
  - If `worker-start` failed with `failedStage`, do not rerun blindly; check `ORCA skills get orchestration --reference recovery-and-cleanup` and reclaim any live failed-start terminal with `ORCA orchestration worker-release --dispatch <id>` (neither `worker-stop` nor `worker-abandon` closes failed-start terminals). For transient `runtime_unavailable` without `failedStage`, follow the CLI's `next` and reuse `--retry-request <id>` if printed.
  - **Transient runtime error (after confirmed `exited`):** allow at most 1 retry on the **same seat**, passing placement and worker flags explicitly (placement is not inherited):

    ```text
    ORCA orchestration worker-start --environment local --run <orca_run_id> \
      --task <failed_task_id> --retry-of <dispatch_id> --worktree current <worker_flags> [--keep-open] --json
    ```

  - **Targeted contract repair via `send`:** If a finished worker produced a `PARTIAL` memo missing a required shared question (`Q2`) or falsifier, reserve and record the continuation against `optional_reserve` first with `python3 HELPER run record --run-dir <run_dir> --slot <slot> --continuation` (refused once `optional_reserve` is exhausted so reserved mandatory stages are never starved), and only if that succeeds continue that exact worker once via `ORCA orchestration send --to dispatch:<id> --subject 'Complete missing Q2' --body-file <path> --json` rather than spawning cold (or accept the memo and disclose the gap).
  - **Idempotent recovery and resume after compaction or replan (`council.py run resume`):** To reconcile on-disk memos against `state.json` without relaunching completed or unsafe slots, run:

    ```text
    python3 HELPER run resume --run-dir <run_dir> [--keep-open]
    ```

    `run resume` classifies `succeeded` slots and any non-ineligible slot with a valid `COMPLETE` memo on disk (including a `dispatched` slot whose `COMPLETE` memo already landed) under `reused_slots`; lists `quota_blocked`, `dispatch_unknown`, `start_failed`, `failed`, unresolved `dispatched` slots without a `COMPLETE` memo, missing-seat slots, and `pending` slots with un-ingested receipts or artifacts on disk under `blocked_slots` with explicit `required_action` (never emitting `worker-start` commands for them); skips leftover `pending` Stage 1 slots once Stage 1 is frozen; prepares missing briefs and emits `<=6`-batched launch commands only for safe `pending` external slots; and surfaces pending downstream Stage 2, audit, or crux-challenge packets once Stage 1 quorum is met (placing exhausted optional launches or un-ingested downstream receipts/artifacts under `blocked_downstream`). Once any missing briefs are created on disk, subsequent identical `run resume` calls produce the same commands without mutating `state_revision` or duplicating `decisions.tsv` rows.
  - **Provider quota limit (`usageLimitReached`):** do NOT retry the same quota-exhausted seat and NEVER silently switch providers or models. Record `--status quota_blocked`. If `quorum_met` is already true with the remaining tracks, you may proceed and explicitly disclose the missing angle as a coverage gap in the Decision Brief and `decisions.tsv`. Otherwise, report the exact error and reset time (`resetsAt`) and present a **multiple-choice selection (with a free-text `Other` option)**: reassign to another seat (or host), drop that track and synthesize now, or wait. Confirm `ORCA orchestration worker-stop --dispatch <id>` only after user choice.
- **Atomic mid-run replanning (`council.py run replan`):** After user approval to reassign or drop a slot, run:

  ```text
  python3 HELPER run replan --run-dir <run_dir> --reassign <slot>=<host|agent/model[:effort]> \
    [--blind true|false] --reason "<user-approved reason>"
  ```

  This allocates a fresh attempt-scoped memo path (`stage1/<slot>-a<attempt>.md`), recomputes `quorum` and `overlaps`, and appends a row to `decisions.tsv`.
- **Mid-run stand-down (operator stop):** If the user asks to stop mid-run, issue `ORCA orchestration worker-stop --dispatch <id>` for every unsettled active dispatch in `<orca_run_id>`, report any `stop_unknown` honestly without claiming cancellation, record `--stage stopped` in `state.json`, and list any completed memos already on disk so partial findings are preserved.

## Stage 2 (Default Final Stage): Synthesis, durable Decision Brief, and graduated audit

Once Stage 1 meets quorum (and opt-in `critique=on` is off), use the deterministic post-Stage-1 digest on `standard` or `deep` multi-memo runs (validated on 4-memo workloads as a conservative default) before proceeding **directly to synthesis**; read short `quick` memos directly where digest scaffolding outweighs context savings:

```text
python3 HELPER digest --run-dir <run_dir> [--allow-incomplete]
```

`council.py digest` is strictly read-only on `state.json` (never mutating `stage` or `state_revision`). It always refuses `stopped` and `aborted` runs (including with `--allow-incomplete`), and refuses runs with an unwritten blind host slot or unmet quorum unless `--allow-incomplete` is passed. It writes `<run_dir>/stage1/digest.json` and `<run_dir>/stage1/digest.md` atomically (refusing symlinked Stage 1 directories or digest targets), joining all accepted memos across `Q1..Qn`, indexing `C1..` claims with `stage1/<slot>.md:<line>` pointers (merging strictly validated `<slot>.ledger.json` sidecars with explicit sidecar provenance when present and falling back cleanly to prose), deduplicating repeated URL and `file:line` citations, and preserving dedicated rival, counter-case, falsifier, and `## Gaps` sections plus labeled dissent bullets verbatim with line pointers. Use `digest.md` as the first-pass comparison map on `standard` and `deep` multi-memo runs and open the full Stage 1 memos at `stage1/<slot>.md:<line>` on decisive cruxes, contradictions, and dissenting passages; read `quick` or short memos directly.

The host writes `<run_dir>/decision-brief.md` when `chair` is `host`. For a dedicated Chair, **never hand-write `chair-brief.md`**: always generate the deterministic synthesis brief and launch command with `council.py chair prepare` so the canonical **Chair synthesis rules**, **Decision Brief format**, accepted memos, coverage gaps, overlaps, and grounding constraints are embedded verbatim:

```text
python3 HELPER chair prepare --run-dir <run_dir> [--as-of YYYY-MM-DD] [--keep-open] [--allow-incomplete]
```

Launch the returned `command`, ingest its receipt with `python3 HELPER run ingest-receipts --run-dir <run_dir> --stage stage4`, wait for `worker_done`, and record completion via `HELPER run record --run-dir <run_dir> --chair-status succeeded` (following `run next` across `launch_prepared_chair` and `wait_for_chair`). Require the worker to write `<run_dir>/decision-brief.md` before `worker_done --report-path`.

### Chair synthesis rules

1. **Decide what matters for this reader.** Apply the Stage 0 Decision Predicate to the reader's goal, constraints and time horizon. Identify the finding that most changes the answer. Use the reader's priorities to choose a course of action and name any assumption that drives that choice.
2. **Weigh the evidence.** Compare each memo's key finding and shared answers across `Q1..Qn`. Follow the lead claim (`C1` in the new format) back to its evidence and counter-case before relying on it. Count a shared primary source once. Check apparent agreement for shared assumptions. Where accounts conflict, explain which evidence fits the situation better or why the conflict remains unresolved. One well-supported objection can overturn a consensus. Never vote or average opposing conclusions.
3. **Match the strength of the advice to the evidence.** Label the brief once using the appropriate verdict.
   - `GROUNDED` means the evidence supports a direct answer under the stated constraints.
   - `CONDITIONAL` means the choice depends on the reader's priorities or risk tolerance. Recommend a default under the stated assumptions and say when the alternative wins.
   - `INCONCLUSIVE` means decisive evidence is missing or conflicting. Name the unknown, what decision to defer, and the smallest check that could settle it.

### Decision Brief format

Use this reading order in the saved brief and the chat response. Keep the opening self-contained. A reader who stops after the first two lines should know the answer, why it fits, and what to do first.

1. **Lead with the answer.** Bold the recommendation and follow it with a short reason tied to the reader's situation. For an informational question, lead with the main finding and explain its significance. Put any condition or uncertainty that limits the answer here.
2. **Next step.** Give one specific action and the result to look for. If the opening already covers it, combine the two. For a purely factual answer, omit this line when no action follows.
3. **Why this makes sense.** Usually give two to four findings, strongest first. Each bullet should connect a concrete observation to its effect on the decision, with the source or memo line alongside it. Group by what matters to the reader. Include the strongest counterargument and the cost or risk of the preferred option when relevant.
4. **What would change the answer.** Pair an observable condition with the action it would justify. For choices the reader owns, show what each option gains and costs. Use a small table only when several scenarios need comparison. Mark missing facts as unknown and use only supported thresholds.

Skip empty headings and repeated conclusions. A simple answer can fit in one paragraph. Keep model names, worker commands and research chronology out of the opening.

End the saved brief with a compact **Evidence and coverage** note. Include the verdict, angles covered, `agent / model / effort / family`, family reuse, overlaps, lost blindness, and the path to `decisions.tsv`. Disclose every dropped, failed, `PARTIAL` or web-blocked angle even when quorum was met. Explain any gap that affects the advice beside the affected finding or in the opening. Include **Attention** when audited. In chat, retain the verdict and material caveats and link to `decision-brief.md` and `decisions.tsv` for detail.

For example, a hypothetical vendor comparison could open like this.

> **Stay with the current vendor at today's prices.** Switching would cost an estimated $6,000 more over your 12-month planning horizon.
>
> **Next step** Ask the new vendor for a fixed migration fee and written confirmation that it will match your current support terms.
>
> **Why this makes sense**
>
> - The new subscription would save $1,000 a month, or $12,000 in year one. (Vendor quote, pricing table)
> - Migration would cost about $18,000 up front. It would take 18 months to recover that cost. (Implementation estimate, section 2)
>
> **When to switch** Switch if the total cost of moving falls below $12,000 and support terms match. You would then save money in year one.

### Verification and delivery

Under `freshness=live`, `HELPER run record` blocks `epistemic-verdict GROUNDED` whenever any accepted slot has live grounding gaps (access gaps, missing valid dates, missing source locators, or ungrounded `fact` claims), unless a passing `verification`, `spot_check`, or `audit` row citing external source locator evidence is logged in `decisions.tsv` first. Internal council artifacts alone do not qualify.

- **Graduated verification (match rigor to stakes):**
  - **Tier 0 (`quick` / low stakes):** direct synthesis, no extra round.
  - **Tier 1 (`standard` / single load-bearing contradiction):** run a single targeted local/web spot-check or one bounded anonymous single-crux challenge via `council.py challenge prepare` (capped at 1 active crux challenge per `plan_revision` and drawn from `optional_reserve`):

    ```text
    python3 HELPER challenge prepare --run-dir <run_dir> --claim "<disputed crux>" \
      [--position-a "<text>"] [--position-b "<text>"] [--evidence-file <path>] [--keep-open] [--offline]
    ```

    Launch the returned `command`, ingest its receipt with `python3 HELPER run ingest-receipts --run-dir <run_dir> --stage challenge`, wait for `worker_done`, and record completion with `python3 HELPER run record --run-dir <run_dir> --challenge-status succeeded` (following `run next` across `launch_prepared_challenge`, `wait_for_challenge`, and `record_challenge_result`). When `critique=off`, the planner sets `plan.rigor.recommend_brief_audit` to `true` for `depth=deep`, `stakes=high`, or when `host_chair_author_overlap` or `chair_author_overlap` is flagged on `medium+` stakes (`stakes != low`). Run the lightweight outside-family **Trail + Brief Audit** (below) whenever `recommend_brief_audit` is `true` or the user explicitly requests `audit=on`.
  - **Tier 2 (explicit `critique=on`):** full cross-family Stage 2 critique (below).

Log every post-Stage-1 verification check, spot-check, coverage decision, or synthesis choice in `decisions.tsv`:

```text
python3 HELPER run log --run-dir <run_dir> --phase synthesis \
  --decision "<what you chose>" --why "<reason>" --evidence "<memo or check pointer>" --result "<outcome>"
```

After any audit, check that the opening recommendation follows from the cited findings and that the next step addresses the reader's decision. Compare the Git snapshot (`HELPER snapshot --compare`) if in a Git repo. Record completion with `HELPER run record --run-dir <run_dir> --stage completed --epistemic-verdict <GROUNDED|CONDITIONAL|INCONCLUSIVE>` using the final brief's verdict, then deliver the answer.

For a targeted follow-up, continue a finished investigator via `ORCA orchestration send --to dispatch:<id>`.

## Optional Lightweight Audit: Trail + Brief Audit (`audit=on` or high stakes)

Cheaper than full Stage 2 peer critique: one outside-family model scans `<run_dir>/decision-brief.md` + `<run_dir>/decisions.tsv` (with Stage 1 memo paths for targeted spot-checks) to catch weak evidence, glossed contradictions, understated gaps, or Chair self-favoring whenever the host or external Chair shares a model family with a Stage 1 track:

1. Prepare the packet after writing `<run_dir>/decision-brief.md`:

   ```text
   python3 HELPER audit prepare --run-dir <run_dir> [--keep-open]
   ```

2. Launch the returned `command`, ingest its receipt (`HELPER run ingest-receipts --run-dir <run_dir> --stage audit`), wait for `worker_done`, and validate the `output_path` returned by `audit prepare` with `--run-dir <run_dir>`. Omit `--out` so `validate-review` writes the revision-scoped validated JSON path by default, records validation in `state.json`, and advances the run to `audit_done` (required before `run record --stage completed` unless waived with `--waive-audit-reason`):

   ```text
   python3 HELPER validate-review --schema audit --run-dir <run_dir> --file <audit_output_path>
   ```

3. Under **Attention** in the saved brief, write `audited by <agent/model>` on its own line followed by each validated flag (or `No flags` when `CLEAN`). If a flag changes the advice, revise the opening, next step and verdict as needed before delivery.

## Optional Opt-In: Full Cross-Family Critique (`critique=on`)

Run Stage 2 cross-family anonymous critique **only** when the user explicitly requests it (for example `/orca-council research critique=on ...` or `--reserved-critic`):

1. Pass `--critique on` (and optionally `--reserved-critic`) to `council.py run init` (or `council.py plan`).
2. After Stage 1 quorum, run `python3 HELPER stage2 prepare --run-dir <run_dir>` to freeze `label_map`, build isolated per-reviewer packets strictly from `plan.review_plan`, and emit tailored `research-critique` JSON schemas.
3. Dispatch fresh blind external reviewers (and write any `reviewer_is_host: true` critique), ingest receipts (`--stage stage2`), and validate each returned `output_path` with `python3 HELPER validate-review --schema research --run-dir <run_dir> --critique-id <id> --file <output_path>` (omit `--out` so `validate-review` writes the revision-scoped validated JSON path by default and never overwrites prior revision evidence).
4. Feed the validated findings (`<critique_id>:<finding_id>`) directly into Chair synthesis.

## Design boundaries (what Orca Council does not do)

Orca Council intentionally excludes five patterns that conflict with cross-family independence, local CLI safety, or consumer quota budgets:

1. **No LLM-written host orchestration scripts.** Control flow, state transitions, receipt correlation, packet isolation, and digest indexing live in audited, deterministic `council.py` subcommands rather than dynamically generated host scripts.
2. **No high-fan-out fleets (`>8` slots) or silent auto-escalation.** Runs stay bounded at `1..8` slots, `<=6` concurrent starts per batch, downward-only effort clamping, and an explicit `optional_reserve` budget.
3. **No single-vendor self-verification or majority-vote filtering.** Independent cross-family seats and evidence-backed Chair synthesis always override vote counts or same-family rubber-stamping.
4. **No autonomous retries on `unverifiable` liveness or silent provider swaps.** Ambiguous worker liveness requires `worker-show` inspection, and quota exhaustion (`usageLimitReached`) stops for explicit operator choice instead of silently switching providers.
5. **No code-editing build loops.** Every council turn is read-only and advisory (guarded by `council.py snapshot` inside Git repos); code implementation stays in dedicated coding skills.

## Worked example: `"should we buy gold under current economic climate"` (2 families, 3 slots/family = 6 slots)

1. **Stage 0 (Host frames ONE clean question, isolates Run, and initializes -- zero-approval default):** Host writes one clean, neutral question plus 3 default assumptions (3-5y horizon, USD investor, hedge vs return goal), shared questions (`Q1..Q3`), and Decision Predicate into `<stage0-question.json>` (no `lenses`), creates an isolated Orca Run (`orca orchestration run-create`), and runs `council.py run init --topic gold-allocation --question "<clean question>" --orca-run-id <id> --topology hybrid --depth standard --stakes high --freshness live --slots-per-family 3 --brief-file <stage0-question.json>` (`decompose=auto -> distributed`, `research_tier=lower`, `critique_enabled: false`, 2 available families `openai` + `google`):
   - **Stage 0.5 Flagship Planner Workers (ALL dispatched as fresh workers reading `stage0-brief.json`; host only coordinates):**
     - `planner-openai` (`codex / gpt-6.3-astra / high`, `openai` worker): reads `stage0-brief.json`, authors `decompose/brief-planner-openai.md` and `decompose/topics-planner-openai.json` for `slot-1`, `slot-3`, `slot-5`.
     - `planner-google` (`antigravity / gemini-4-neon / high`, `google` fresh worker): reads `stage0-brief.json`, authors `decompose/brief-planner-google.md` and `decompose/topics-planner-google.json` for `slot-2`, `slot-4`, `slot-6`.
   - **Stage 1 One-Level-Lower Researchers (each family launches immediately when its own planner finishes):**
     - `slot-1`, `slot-3`, `slot-5` (`openai`): `codex / gpt-6.2-sol` (investigating `planner-openai`'s 3 topics).
     - `slot-2`, `slot-4`, `slot-6` (`google`): `antigravity / gemini-helium` (investigating `planner-google`'s 3 topics).
2. **Stage 0.5 -> Stage 1 (Pipelined per-family execution -- zero global barrier):** Host runs `council.py decompose prepare`, launches BOTH `planner-openai` and `planner-google` in parallel, ingests receipts (`run ingest-receipts --stage decompose`), and waits for wakes. Whichever family planner finishes first (say `planner-openai`) immediately triggers `council.py decompose apply` -> `council.py stage1 prepare --only-pending` -> launch `slot-1, slot-3, slot-5` -> `run ingest-receipts --stage stage1 --slots slot-1,slot-3,slot-5` while `planner-google` is still running. When `planner-google` finishes, host runs `council.py decompose apply` -> `council.py stage1 prepare --only-pending` -> launch `slot-2, slot-4, slot-6` -> `run ingest-receipts --stage stage1 --slots slot-2,slot-4,slot-6` (all 6 concurrent slots fit inside `max_concurrent_starts: 6`).
3. **Stage 2 (Digest, deterministic Chair brief & Trail+Brief Audit).** Once Stage 1 meets quorum, the host runs `council.py run status` and `council.py digest`. If a dedicated Chair is configured, the host runs `council.py chair prepare`, launches the returned command, ingests the receipt (`--stage stage4`), and records completion (`--chair-status succeeded`). The Chair opens `<run_dir>/decision-brief.md` with the recommendation for the assumed investment goal and horizon, followed by the first action, supporting findings and conditions that would change the advice. The host runs one outside-family audit (`stakes=high`), incorporates the findings, marks `--stage completed` and links the brief and `decisions.tsv` in chat.
