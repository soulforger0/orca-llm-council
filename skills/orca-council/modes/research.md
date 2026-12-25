# Research

Dynamic, host-designed multi-model research and decision council. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Use **Research** for complex, open-ended, or high-stakes questions where one model answering in one pass is too shallow or biased: investing and macro analysis, business strategy, market and vendor comparisons, policy or risk assessments, and major technical architecture decisions.

**Core rule:** Every memo must be reviewed by a model family that did not author it whenever 2+ families are available, and every run persists its state and memos under `~/.agents/orca-council/runs/<run-id>/` so recovery, retries, and Stage 3 lookups survive context compaction or provider interruptions.

## Stage 0: Classify, plan, and initialize the run

1. **Classify the question on five axes:**
   - **Question type:** factual aggregation, evaluative decision, forecast, design trade-off, or diagnostic.
   - **Stakes:** low, medium, or high.
   - **Evidence breadth:** single domain vs several distinct domains.
   - **Values dependence:** whether risk appetite, time horizon, or personal goals shift the answer.
   - **Freshness:** whether live data (prices, rates, releases) is required.

   Pick the lowest topology and workflow depth that fit (or honor explicit user overrides `style=tracks|panel|hybrid|thesis|hypotheses`, `depth=quick|standard|deep`, `critique=on|off`):

   | Question profile | Topology | Depth preset | Stage 2 critique |
   |---|---|---|---|
   | Single domain, low stakes, narrow check | **Downgrade to Ask** (unless Research explicitly requested) | `quick` | off |
   | Distinct evidence domains, medium stakes | `tracks` (disjoint scopes + 2-3 shared decision questions) | `standard` | on |
   | Framing or strategic judgment dominates | blind `panel` (same brief to all seats) | `standard` | on |
   | Binary choice or user already leaning | `thesis` (paired thesis / antithesis with concession triggers) | `standard` / `deep` | on |
   | Root cause, diagnosis, or forecast | `hypotheses` (3-5 competing hypotheses scored across evidence) | `deep` | on |
   | High stakes + multiple evidence domains | `hybrid` (disjoint tracks + shared decision questions + red-team) | `deep` | on |

2. **Compute a structurally independent plan with `council.py plan`:**

   ```text
   python3 HELPER plan --host-agent <agent> --host-model <model> [--host-effort <current_effort>] \
     --topology <tracks|panel|hybrid|thesis|hypotheses> --depth <quick|standard|deep> \
     [--slots <1-4>] [--critique <auto|on|off>] [--reserved-critic] --out /tmp/council-plan.json
   ```

   `HELPER plan` solves `(researcher, critic)` jointly, enforces per-memo reviewer independence (`review_plan`: `memo_slot -> author_family -> reviewer_seat`), scales `quorum` to available families, and surfaces any `overlaps` or `warnings`:
   - **1 family:** host-only or disclosed same-family fresh sessions (no independent-review credit).
   - **2 families (`H, B`):** both `H` and `B` author blindly and cross-review *only* each other's memo (zero self-review), disclosing chair overlap (`host` or `B`).
   - **3 families (`H, B, C`):** `H` chairs (non-author when `chair=host`); `B` and `C` author blindly and cross-review only the other family (or pass `--reserved-critic` to hold `C` as a whole-report outsider). If 3 slots are requested, `H` takes `slot-3`, reviewers rotate with zero self-review, and chair overlap is disclosed.
   - **4+ families (`H, B, C, D...`):** `H` chairs, `B` and `C` investigate, `D` reviews all memos independently.

3. **Single merged pre-flight checkpoint (only when needed):**
   - If values dependence is high with missing constraints, routing is ambiguous, or the plan is `deep` with 3+ workers, ask **one compact batch** combining at most 2-3 constraint questions (with sensible defaults) alongside the Workflow Plan table so the user can reply "use defaults" or adjust in seconds.
   - Otherwise state your assumptions in 2 lines, print the concise **Workflow Plan** table (`stage`, `slot/track`, `role -> agent / model / effort / family`, `reviewer`, and any disclosed `overlaps`), and proceed immediately.

4. **Initialize persistent run state (`council.py run init`):**

   ```text
   python3 HELPER run init --topic "<short-slug>" --question "<user question>" --plan-file /tmp/council-plan.json
   ```

   This creates `<run_dir>` under `~/.agents/orca-council/runs/<YYYYMMDD-HHMM>-<slug>-<4hex>/` with atomic `state.json`, `stage1/receipts/`, and `stage2/`. Capture an optional Git snapshot (`HELPER snapshot --repo <cwd> --base HEAD --out <run_dir>/pre-snapshot.json`) when inside a Git repo.

## Stage 1: File-first parallel blind fan-out

- Write one self-contained brief per worker (`<run_dir>/stage1/brief-<slot>.md`) containing:
  1. **Question and constraints** close to the user's own words.
  2. **Your scope and what is NOT your scope** (for `tracks`/`hybrid`), plus **2-3 shared decision questions** every track answers from its lens so memos stay joinable.
  3. **File-first transport contract:** write the complete memo (about 800-1500 words, numbered claims `C1, C2, ...` with dates and sources, labeled fact / estimate / assumption / judgment, explicit gaps including lack of web access, and falsifiers; for `deep` runs optionally end with the fenced JSON ledger from `HELPER schema memo-ledger`) to the exact absolute path `<run_dir>/stage1/<slot>.md` **before** calling `orca orchestration send --type worker_done --report-path <run_dir>/stage1/<slot>.md` (passing `--task-id`, `--dispatch-id`, and `--outcome succeeded`).
  4. **Read-only project boundary:** explicitly state *"Writing your memo inside `<run_dir>` is allowed and expected. Do NOT create, edit, or delete any project files, and do not commit, push, or spawn workers."*
- Launch all Stage 1 workers in parallel in one shell command per `ORCA skills get orchestration --reference parallel-start`, saving receipts to `<run_dir>/stage1/receipts/` (never `mktemp`).
- Immediately persist each `task_id`, `dispatch_id`, `receipt_path`, and `orca_run_id` into `state.json`:

  ```text
  python3 HELPER run record --run-dir <run_dir> --stage stage1_running --orca-run-id <run_id> \
    --slot <slot_id> --task-id <task_id> --dispatch-id <dispatch_id> --status dispatched --receipt-path <receipt>
  ```

- If the host owns a slot in `plan.slots`, write `<run_dir>/stage1/<host_slot>.md` completely blind before reading any worker reply. End your turn so Orca wakes you as workers report back.

## Quorum, timeouts, and recovery

- Check on-disk artifacts and quorum anytime (including after compaction or a partial failure) with:

  ```text
  python3 HELPER run status --run-dir <run_dir>
  ```

- **File-first recovery:** If a worker hits a quota limit, times out, or drops its `worker_done` notification, inspect `<run_dir>/stage1/<slot>.md`, `ORCA orchestration worker-show --dispatch <id>`, and `ORCA orchestration worker-read --dispatch <id> --source transcript` *before* taking action. Silence never proves exit. A valid on-disk memo can inform synthesis (noting unconfirmed completion).
- **Retrying a confirmed failure:** After confirming failure, allow at most 1 retry on the **same seat** using the persisted `task_id` from `state.json`:

  ```text
  ORCA orchestration worker-start --environment local --task <failed_task_id> --retry-of <dispatch_id> --json
  ```

  Never silently switch models or providers after a quota or runtime error; report the exact error and let the user choose.
- **Quorum check:** If `quorum_met` is false (`< min_memos` or `< min_families`), stop, report the exact failure per slot, and ask the user whether to retry, switch seat, or continue degraded. If `quorum_met` is true with a missing non-essential slot, proceed and name the missing coverage in the Decision Brief.

## Stage 2: Structurally independent anonymous critique (when enabled)

1. **Shuffle, strip attribution, and fence as untrusted data:**

   ```text
   python3 HELPER anonymize --run-dir <run_dir>
   ```

   This writes `<run_dir>/stage2/anonymized-memos.md` (with `<<<BEGIN UNTRUSTED MEMO A ...>>>` fences and a seeded shuffle) and records the host-only `label_map` and `shuffle_seed` in `state.json`. Structural family separation from `review_plan` is the primary defense against self-preference; anonymization is secondary hygiene and never guarantees style anonymity.
2. **Dispatch each reviewer only the memos it is eligible to review** per `plan.review_plan`:
   - In `reserved_critic` mode: dispatch a fresh blind critic worker with all anonymized memos.
   - In `peer_rotation` mode: send each reviewer *only* the anonymized memo(s) authored by other families (fresh worker for blind critique, or `orca orchestration send --to dispatch:<id>` continuation when appropriate; if a continuation returns `started_fresh` or `consumer_fenced`, resend with the memo inline).
   - Never include model or agent names in the critique brief. Include the untrusted-data warning and the exact JSON schema from `python3 HELPER schema research-critique`. Instruct the reviewer to write its full critique to `<run_dir>/stage2/critique-<id>.md` before `worker_done --report-path`.
3. **Validate deterministically with the Research schema** (no `APPROVED/REVISE/BLOCKED` gate; rejects multi-JSON-block outputs):

   ```text
   python3 HELPER validate-review --schema research --expected-memos A,B \
     --file <run_dir>/stage2/critique-<id>.md --agent <agent> --model <model> --effort <effort> \
     --out <run_dir>/stage2/critique-<id>-validated.json
   ```

## Stage 3: Targeted verification (conditional, cap 1 round)

Run only when Stage 2 flags a **load-bearing** claim as `Disputed` (or missing a decisive fact) AND that claim is checkable. Verify directly via search/files/commands yourself, or send one narrow verification question via `orca orchestration send --to dispatch:<id>`. Never open an unbounded loop.

Apply strict non-vote-counting Evidence Audit tiers:
- **`Verified`:** host checked the primary source/file/command in this run with an explicit date.
- **`Corroborated`:** two or more independently host-checked primary sources agree (repeated model citations of one source never count as corroboration).
- **`Disputed`:** conflicting primary sources or an unresolved `high` finding stands.
- **`Unverified`:** could not be checked (including when host or workers lack web access).

## Stage 4: Chair synthesis and Decision Brief

If `chair` is `host`, synthesize directly; if `chair` is a dedicated configured model, dispatch one final read-only synthesis worker (writing to `<run_dir>/chair-brief.md` before `worker_done --report-path`) with the fenced anonymized memos, validated Stage 2 findings, and Stage 3 host-verified facts, then verify every citation yourself before presenting.

Enforce the **anti-majority judicial rule:** an unrefuted, evidence-backed minority finding overrides repeated unsupported consensus. Compare the Git snapshot (`HELPER snapshot --compare`) if in a Git repo, de-anonymize the workflow ledger, and deliver one structured **Decision Brief**:

1. **Recommendation / Verdict:** direct, conditional answer tied to user constraints (never averaged into mush).
2. **Workflow ledger & disclosures:** stages executed, `(agent / model / effort / family)` per seat, and any disclosed overlaps (`host_chair_author_overlap`, `chair_author_overlap`, `single_family_review`) or partial failures.
3. **Where the council agrees:** high-confidence points supported by evidence across families.
4. **Where the council disagrees (Cruxes & Conditional Rules):** each real fault line, strongest case per side, and what evidence or preference flips the choice (preserve surviving minority dissents).
5. **Evidence audit:** concise table of load-bearing claims marked `Verified`, `Corroborated`, `Disputed`, or `Unverified` with dates and sources.
6. **Key risks and falsification triggers:** concrete observable conditions that would flip the recommendation.
7. **Suggested next steps:** bounded actions and any remaining user-only decisions.

## Worked example: `"should we buy gold under current economic climate"` (3 families)

1. **Stage 0 (Classify & plan):** Host merges 3 quick constraint defaults (3-5 year horizon, USD investor, hedge vs return goal) with the Workflow Plan from `council.py plan --topology hybrid --depth deep`:
   - `chair`: `host` (`antigravity / gemini-4-neon`, `google`, non-author).
   - `slot-1` (`researcher`, `codex / gpt-6.3-astra / high`, `openai`): Macro regime, 10Y TIPS real yields, Fed path, USD, plus shared decision questions.
   - `slot-2` (`investigator`, `antigravity / claude-opus-5-5 / high`, `anthropic`): Central bank demand, geopolitical risk premia, bear case, drawdown/opportunity cost vs TIPS/T-bills/equities, plus shared decision questions.
   - `review_mode`: `peer_rotation` (`slot-1` reviewed by `anthropic`; `slot-2` reviewed by `openai` -- zero self-review).
   Host runs `council.py run init` to create `<run_dir>/state.json`.
2. **Stage 1 (Parallel blind fan-out):** Both workers write complete memos to `<run_dir>/stage1/slot-1.md` and `slot-2.md` before `worker_done --report-path`. Host records `task_id` and `dispatch_id` per slot in `state.json`.
3. **Stage 2 (Structurally independent anonymous critique):** Host runs `council.py anonymize --run-dir <run_dir>`, sends each reviewer only the other family's fenced anonymized memo, and validates each critique with `council.py validate-review --schema research`.
4. **Stage 3 (Targeted verification, max 1 round):** Host directly checks any disputed load-bearing 10Y TIPS yield or central bank tonnage figure.
5. **Stage 4 (Chair synthesis):** Non-author host Chair delivers the Decision Brief with crux-based conditional allocation rules, verified Evidence Audit, and falsification triggers.
