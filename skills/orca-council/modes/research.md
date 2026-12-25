# Research

Dynamic, host-designed multi-model research and decision council. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Use **Research** for complex, open-ended, or multi-faceted questions where breaking the problem into parallel angles produces far stronger coverage than one pass: investing and macro analysis, business strategy, market and vendor comparisons, policy or risk assessments, and major technical architecture decisions.

**Core rules:**
1. **Assign evidence angles first, then map models.** Stage 0 dynamically picks the number of slots (`1` to `8`, typically `2` to `5`) based on how many genuinely distinct areas, subtopics, or viewpoints the question requires. Static config roles (`default_guest`, `researcher`, `critic`, `chair`) supply eligible seats and effort budgets -- never topic personas.
2. **Aim for model diversity first, allow clean reuse when needed.** `council.py plan` distributes slots round-robin across available vendor families first so every active family participates before any repeats. When the task needs more slots than available families (for example 4 angles across 2 families), reusing the same model on distinct angles is expected and valid.
3. **Fast, direct pipeline by default.** Default Research runs **Stage 0 (Decompose & Plan) -> Stage 1 (Parallel Blind Fan-Out) -> Stage 2 (Direct Chair Synthesis & Decision Brief)**. Cross-family critique (`critique=on`) is **off by default** and there is no separate verification stage, keeping token usage and latency lean.
4. **Zero-input default & persistent state.** Never pause to ask the user to approve the plan; state concise assumptions and launch Stage 1 immediately. Persist state and attempt-scoped memos under `~/.agents/orca-council/runs/<run-id>/` so recovery survives compaction or worker failures.

## Stage 0: Classify, decompose dynamic slots, plan, and initialize

1. **Classify the question on five axes:**
   - **Question type:** factual aggregation, evaluative decision, forecast, design trade-off, or diagnostic.
   - **Stakes:** low, medium, or high.
   - **Evidence breadth:** how many distinct areas, subtopics, or viewpoints actually matter.
   - **Values dependence:** whether risk appetite, time horizon, or personal goals shift the answer.
   - **Freshness:** whether live data (prices, rates, releases) is required.

   Pick the topology, depth, and dynamic slot count that fit the task (or honor explicit user overrides `style=tracks|panel|hybrid|thesis|hypotheses`, `depth=quick|standard|deep`, `slots=N`, `critique=on|off`):

   | Question profile | Topology | Typical dynamic slots | Word ceiling / memo |
   |---|---|---|---|
   | Single narrow check | **Downgrade to Ask** (unless Research explicitly requested) | 1 guest + host | 400-600 words |
   | Multiple distinct areas / domains / subtopics | `tracks` (disjoint scopes + 2-3 shared decision questions) | 2-5 (1 per distinct area) | 800-1200 words |
   | Framing or strategic judgment dominates | blind `panel` (identical neutral brief to all seats) | 2-3 | 800-1200 words |
   | Binary choice or user already leaning | `thesis` (paired thesis / antithesis + symmetric concession triggers) | 2 | 800-1500 words |
   | Root cause, diagnosis, or forecast | `hypotheses` (3-5 competing hypotheses including "other") | 2-4 | 1000-1500 words |
   | High stakes + multiple domains + explicit bear/risk angle | `hybrid` (disjoint domain tracks + dedicated risk/bear angle) | 3-5 | 1000-1500 words |

2. **Choose dynamic slot count (`N`) with the Deletion Test:**
   - Break the task into genuinely distinct angles, areas, or viewpoints.
   - Apply the **Deletion Test** to every planned slot: *"What decision-changing insight or area would disappear if we dropped this slot?"* Keep every slot that covers a distinct area; merge redundant ones (or use `panel` when you want identical blind replication).
   - Do **not** cap `N` to the number of signed-in model families. If a question genuinely spans 4 areas and you have 2 families, use `--slots 4`: `council.py plan` assigns families round-robin (`A, B, A, B`) so diversity is maximized while every angle gets a dedicated, clean-context investigator.
   - Match the brief contract to the topology:
     - `tracks` / `hybrid`: disjoint `(angle/area, source class, method, exclusions)` per slot + 2-3 shared decision questions (`Q1..Q3`) every slot answers so memos stay joinable.
     - `panel`: identical neutral question, constraints, and shared questions.
     - `thesis`: opposing propositions with symmetric evidence standards and explicit concession triggers.
     - `hypotheses`: shared list of 3-5 competing hypotheses (including "other") tested against distinct evidence streams.
   - Optionally save the Stage 0 decomposition as JSON (`constraints`, `shared_questions`, `lenses`) and pass `--brief-file <path>` to `council.py plan` (which automatically sets slot count to `len(lenses)` when `--slots` is omitted and saves lenses into `state.json`).

3. **Compute the plan with `council.py plan`:**

   ```text
   python3 HELPER plan --host-agent <agent> --host-model <model> [--host-effort <current_effort>] \
     --topology <tracks|panel|hybrid|thesis|hypotheses> --depth <quick|standard|deep> \
     --slots <1-8> [--critique off|on] [--brief-file <stage0-brief.json>] --out /tmp/council-plan.json
   ```

   `HELPER plan` distributes the `N` slots round-robin across available families (outside-host families first, then at most 1 host-authored slot, with any extra slots on the host family dispatched as fresh parallel workers with full `worker_flags`), scales a guaranteed-feasible `quorum` (`feasible: true`, tolerating 1 dropped track when `N >= 3`), and defaults `critique_enabled` to `false`.

4. **Proceed immediately without plan approval (zero-input default):**
   - **Aim for zero user input during a council run.** Never pause to ask the user to approve the Research plan or answer clarifying questions before launching Stage 1.
   - If constraints or preferences (such as horizon, risk tolerance, or currency) are unspecified, pick sensible defaults, state them in 1-2 lines alongside the concise **Workflow Plan** table (`slot/track`, `angle`, `agent / model / effort / family`), and **proceed immediately to Stage 1**. Express value-dependent forks as conditional rules in the final Decision Brief rather than interrupting mid-run.
   - If user input is ever genuinely unavoidable (for example a quorum breach or provider quota failure), always present a structured **multiple-choice selection with a free-text option** (`ask_question` / `AskUserQuestion` / `AskQuestion`, which adds free-text `Other` automatically; or numbered options with `(Recommended)` first plus a final free-text option when no picker tool exists).

5. **Initialize persistent run state (`council.py run init`):**

   ```text
   python3 HELPER run init --topic "<short-slug>" --question "<user question>" --plan-file /tmp/council-plan.json
   ```

   This creates `<run_dir>` under `~/.agents/orca-council/runs/<YYYYMMDD-HHMM>-<slug>-<4hex>/` with atomic `state.json` and `stage1/receipts/`. Capture an optional Git snapshot (`HELPER snapshot --repo <cwd> --base HEAD --out <run_dir>/pre-snapshot.json`) when inside a Git repo.

## Stage 1: File-first parallel blind fan-out

- Write one self-contained brief per worker (`<run_dir>/stage1/brief-<slot>.md`) containing:
  1. **Neutral question, constraints, and as-of date** close to the user's own words (omit host leaning and sibling conclusions).
  2. **Investigator Prompt Contract:**
     > Investigate `[angle / area / uncertainty]` using `[source class and method]`. Leave `[exclusions]` out. Name the strongest rival explanation or counter-case and what observation would distinguish it. Keep within the depth word ceiling (`quick` 400-600w, `standard` 800-1200w, `deep` 1000-1500w). For each key claim give numbered ID (`C1, C2, ...`), type (`fact|estimate|assumption|judgment`), concrete source/file locator and date, and what would change your conclusion. Answer each shared decision question (`Q1..Qn`) concisely or state what remains unknown. Flag inaccessible evidence (including lack of web access).
  3. **File-first transport contract:** write the complete memo to the exact absolute path from `state.json` (`slots.<slot>.memo_path`, e.g. `<run_dir>/stage1/<slot>.md`) **before** calling `orca orchestration send --type worker_done --report-path <memo_path>` (passing `--task-id`, `--dispatch-id`, and `--outcome succeeded`).
  4. **Read-only project boundary:** explicitly state *"Writing your memo inside `<run_dir>` is allowed and expected. Do NOT create, edit, or delete any project files, and do not commit, push, or spawn workers."*
- Launch Stage 1 workers in parallel in one shell command per `ORCA skills get orchestration --reference parallel-start` (batching up to 4 workers at once if `N > 4` external workers, launching the next batch as workers return), saving each worker's stdout/stderr to `<run_dir>/stage1/receipts/<slot>.out` and `<slot>.err` (never `mktemp`).
- Immediately correlate receipts and persist `orca_run_id`, `task_id`, and `dispatch_id` atomically into `state.json`:

  ```text
  python3 HELPER run ingest-receipts --run-dir <run_dir> --stage stage1
  ```

  If any expected slot has `missing`, `cutoff_or_empty`, `cutoff_or_invalid_json`, or `error`, check `ORCA orchestration worker-list --environment local` before retrying; never start a duplicate worker blindly.
- If the host owns a slot (`is_host: true`), write its memo to `slots.<host_slot>.memo_path` **completely blind** before reading any worker reply. End your turn so Orca wakes you as workers report back.

## Quorum, quota failures, retries, and mid-run replanning

- Check on-disk artifacts and quorum anytime (including after compaction or partial failure) with:

  ```text
  python3 HELPER run status --run-dir <run_dir>
  ```

  Only non-empty memos on eligible slots (`dispatched` / `completed`) count toward `quorum_met`; files on `failed`, `stopped`, `quota_blocked`, or `dropped` slots are surfaced separately under `unconfirmed_artifacts`.
- **File-first inspection before acting:** If a worker escalates, times out, or drops `worker_done`, inspect `<memo_path>`, `ORCA orchestration worker-show --dispatch <id>`, and `ORCA orchestration worker-read --dispatch <id> --source transcript` first.
- **Transient failure vs. provider quota limit (`usageLimitReached`):**
  - **Transient runtime error (after confirmed exit):** allow at most 1 retry on the **same seat** using the persisted `task_id`:

    ```text
    ORCA orchestration worker-start --environment local --task <failed_task_id> --retry-of <dispatch_id> --json
    ```

  - **Provider quota limit (`usageLimitReached`):** do NOT retry the same quota-exhausted seat and NEVER silently switch providers or models. Record `--status quota_blocked`. If `quorum_met` is already true with the remaining tracks, you may proceed directly and note the skipped angle in the Decision Brief. Otherwise, report the exact error and reset time (`resetsAt`) and present a **multiple-choice selection (with a free-text `Other` option)** so the user can choose: reassign to another seat (or host), drop that track and synthesize now, or wait. Confirm `ORCA orchestration worker-stop --dispatch <id>` only after user choice.
- **Atomic mid-run replanning (`council.py run replan`):** After user approval to reassign or drop a slot, run:

  ```text
  python3 HELPER run replan --run-dir <run_dir> --reassign <slot>=<host|agent/model[:effort]> \
    [--blind true|false] --reason "<user-approved reason>"
  ```

  This allocates a fresh attempt-specific memo path (`stage1/<slot>-a<attempt>.md`) and recomputes `quorum` and `overlaps` atomically.

## Stage 2 (Default Final Stage): Chair synthesis and Decision Brief

Once Stage 1 meets quorum (and opt-in critique is off), proceed **directly to synthesis** -- no separate cross-family critique round and no separate verification loop.

If `chair` is `host`, synthesize directly; if `chair` is a dedicated configured model, dispatch one final read-only synthesis worker (writing to `<run_dir>/chair-brief.md` before `worker_done --report-path` and tracking via `HELPER run record --chair-task-id ... --chair-dispatch-id ... --chair-status ...`) with all Stage 1 memos.

Apply the **Chair Synthesis Rules**:
- **Anti-majority rule:** never average opposing views or count votes; an evidence-backed point from one track overrides repeated unsupported claims.
- **Cross-track join & contradiction check:** compare all `N` memos across the shared decision questions (`Q1..Qn`), call out direct contradictions or shared unverified assumptions, and collapse duplicate citations of one primary source.
- **Light spot-check only when trivial:** if a single local file/line claim is obviously load-bearing and contradicts another track, spot-check it directly without opening a multi-round verification loop; otherwise mark claims clearly as grounded vs assumption/unverified.

Compare the Git snapshot (`HELPER snapshot --compare`) if in a Git repo, mark `--stage completed` in `state.json`, and deliver one crisp **Decision Brief**:

1. **Recommendation / Verdict:** direct, conditional answer tied to user constraints.
2. **Workflow ledger:** tracks/angles covered, `(agent / model / effort / family)` per slot, family distribution (noting any reused models across angles), and any missing tracks or overlaps.
3. **Key findings by angle & where tracks agree:** concise synthesis of what each distinct angle uncovered.
4. **Key tensions, trade-offs & cruxes:** real disagreements across tracks, strongest case per side, and what evidence or user preference flips the choice.
5. **Key risks, gaps & falsification triggers:** concrete observable conditions that would flip the recommendation plus major unverified assumptions or coverage gaps.
6. **Suggested next steps:** bounded actions and any remaining user-only decisions.

## Optional Opt-In: Cross-family critique (`critique=on`)

Run Stage 2 cross-family anonymous critique **only** when the user explicitly requests it (for example `/orca-council research critique=on ...` or `--reserved-critic`):

1. Pass `--critique on` (and optionally `--reserved-critic`) to `council.py plan`.
2. After Stage 1 quorum, run `python3 HELPER stage2 prepare --run-dir <run_dir>` to freeze `label_map`, build isolated per-reviewer packets strictly from `plan.review_plan`, and emit tailored `research-critique` JSON schemas.
3. Dispatch fresh blind external reviewers (and write any `reviewer_is_host: true` critique), then validate each output with `python3 HELPER validate-review --schema research --run-dir <run_dir> --critique-id <id> --file <output_path> --out <run_dir>/stage2/<id>-validated.json`.
4. Feed the validated findings (`<critique_id>:<finding_id>`) directly into Chair synthesis.

## Worked example: `"should we buy gold under current economic climate"` (4 dynamic slots, 2 families)

1. **Stage 0 (Decompose, plan & init -- zero-approval default):** Host breaks the question into 4 distinct angles via the Deletion Test, states 3 concise default assumptions (3-5 year horizon, USD investor, hedge vs return goal), runs `council.py plan --topology hybrid --depth standard --slots 4` (`critique_enabled: false`, 2 available families `openai` + `google`), and proceeds immediately:
   - `slot-1` (`codex / gpt-6.3-astra / high`, `openai`): Real yields (10Y TIPS), Fed policy trajectory, inflation expectations, and USD regime.
   - `slot-2` (`antigravity / gemini-4-neon / high`, `google`, host blind): Central bank sovereign buying, structural demand, and geopolitical risk premia.
   - `slot-3` (`codex / gpt-6.3-astra / high`, `openai`): Bear case, historical drawdowns in rising-real-yield regimes, and valuation/crowding risk.
   - `slot-4` (`antigravity / gemini-4-neon / high`, `google`, fresh worker): Opportunity cost & portfolio sizing vs T-bills, TIPS, equities, and ETF/physical implementation costs.
2. **Stage 1 (Parallel blind fan-out):** Host launches `slot-1`, `slot-3`, and `slot-4` in parallel, ingests receipts (`council.py run ingest-receipts --stage stage1`), and writes `slot-2` blind while workers run.
3. **Stage 2 (Direct Chair synthesis):** Host joins all 4 angles directly into a structured Decision Brief with conditional allocation rules, key cruxes, risks, and falsification triggers -- zero extra critique or verification rounds.
