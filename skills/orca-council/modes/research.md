# Research

Dynamic, host-designed multi-model research and decision council. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Use **Research** for complex, open-ended, or high-stakes questions where one model answering in one pass is too shallow or biased: investing and macro analysis, business strategy, market and vendor comparisons, policy or risk assessments, and major technical architecture decisions.

**Core rules:**
1. **Assign evidence questions before assigning models.** Static config roles (`default_guest`, `researcher`, `critic`, `chair`) supply eligible seats and effort budgets. Stage 0 assigns ephemeral, per-run **evidence lenses** (never persistent topic personas).
2. **Every memo is reviewed by a model family that did not author it** whenever 2+ families are available, enforced via per-reviewer packets from `council.py stage2 prepare`.
3. **Every run persists state and attempt-scoped artifacts** under `~/.agents/orca-council/runs/<run-id>/` so recovery, replanning, and Stage 3/4 lookups survive context compaction or provider interruptions.

## Stage 0: Classify, decompose lenses, plan, and initialize the run

1. **Classify the question on five axes:**
   - **Question type:** factual aggregation, evaluative decision, forecast, design trade-off, or diagnostic.
   - **Stakes:** low, medium, or high.
   - **Evidence breadth:** single domain vs several distinct domains.
   - **Values dependence:** whether risk appetite, time horizon, or personal goals shift the answer.
   - **Freshness:** whether live data (prices, rates, releases) is required.

   Pick the lowest topology and depth that fit (or honor explicit user overrides `style=tracks|panel|hybrid|thesis|hypotheses`, `depth=quick|standard|deep`, `critique=on|off`):

   | Question profile | Topology | Depth preset | Stage 2 critique | Word ceiling / memo |
   |---|---|---|---|---|
   | Single domain, low stakes, narrow check | **Downgrade to Ask** (unless Research explicitly requested) | `quick` | off | 400-600 words |
   | Distinct evidence domains, medium stakes | `tracks` (disjoint lenses + 2-3 shared decision questions) | `standard` | on | 800-1200 words |
   | Framing or strategic judgment dominates | blind `panel` (identical neutral brief to all seats) | `standard` | on | 800-1200 words |
   | Binary choice or user already leaning | `thesis` (paired thesis / antithesis + symmetric concession triggers) | `standard` / `deep` | on | 800-1500 words |
   | Root cause, diagnosis, or forecast | `hypotheses` (3-5 competing hypotheses including "other") | `deep` | on | 1200-1500 words |
   | High stakes + multiple evidence domains | `hybrid` (disjoint tracks + shared decision questions + red-team) | `deep` | on | 1200-1500 words |

2. **Decompose per-run evidence lenses with the Deletion Test:**
   - Start from the decision frame: concrete options (including status quo), time horizon, baseline, decision threshold, and the key uncertainties that could reverse the action.
   - Apply the **Deletion Test** to every planned track: *"What decision-changing evidence would disappear if we dropped this track?"* If nothing would disappear, merge the track or explicitly choose blind `panel` replication instead of splitting arbitrarily.
   - Default to **2 tracks**. Add a 3rd author only when a genuinely distinct, uncovered evidence test exists.
   - Match the brief contract to the topology:
     - `tracks` / `hybrid`: disjoint `(uncertainty, source class, method, exclusions)` per lens + 2-3 shared decision questions (`Q1..Q3`) every lens answers so memos stay joinable.
     - `panel`: identical neutral question, constraints, and shared questions (no disjoint scopes).
     - `thesis`: opposing propositions with symmetric evidence standards and explicit concession triggers.
     - `hypotheses`: shared list of 3-5 competing hypotheses (including "other") tested against distinct evidence streams with discriminating observations.
   - Optionally persist the Stage 0 decomposition as a JSON brief spec (`constraints`, `shared_questions`, `lenses`) and pass `--brief-file <path>` to `council.py plan` so it validates unique lens IDs, warns on duplicate `(sources, method)` outside `panel`, and stores the lenses in `state.json` across compaction.

3. **Compute a structurally independent, feasible plan with `council.py plan`:**

   ```text
   python3 HELPER plan --host-agent <agent> --host-model <model> [--host-effort <current_effort>] \
     --topology <tracks|panel|hybrid|thesis|hypotheses> --depth <quick|standard|deep> \
     [--slots <1-4>] [--critique <auto|on|off>] [--reserved-critic] \
     [--brief-file <stage0-brief.json>] --out /tmp/council-plan.json
   ```

   `HELPER plan` solves `(researcher, critic)` jointly, enforces per-memo reviewer independence (`review_plan`), guarantees a feasible `quorum` (`feasible: true`), computes exact overlaps from actual Stage 1 authors and Stage 2 reviewers (`chair_author_overlap`, `chair_reviewer_overlap`, `host_chair_author_overlap`), and handles all family counts:
   - **1 family:** host-only or disclosed same-family fresh sessions (no independent-review credit).
   - **2 families (`H, B`):** both `H` and `B` author blindly and cross-review *only* each other's memo (zero self-review), disclosing chair overlap (`host_chair_author_overlap` or `chair_author_overlap`).
   - **3 families (`H, B, C`):** `H` chairs (non-author when `chair=host`); `B` and `C` author blindly and cross-review only the other family. Passing `--reserved-critic` holds `C` as a dedicated whole-report critic (1 outside author with scaled feasible quorum by default, or pass `--slots 2` for host co-authoring with disclosed `host_chair_author_overlap`). If 3 slots are requested, `H` takes `slot-3`, reviewers rotate with zero self-review, and chair overlap is disclosed.
   - **4+ families (`H, B, C, D...`):** `H` chairs, the configured/overridden `critic` (when distinct from `host` and `researcher`) is reserved as whole-report critic first, and the remaining outside families investigate Stage 1.

4. **Proceed immediately without plan approval (zero-input default):**
   - **Aim for zero user input during a council run.** Never pause to ask the user to approve the Research plan or answer clarifying questions before launching Stage 1.
   - If constraints or preferences (such as horizon, risk tolerance, or currency) are unspecified, pick sensible defaults, state them in 1-2 lines alongside the concise **Workflow Plan** table (`stage`, `slot/track`, `role -> agent / model / effort / family`, `reviewer`, and any disclosed `overlaps`), and **proceed immediately to Stage 1**. Express value-dependent forks as conditional rules in the final Decision Brief rather than interrupting mid-run.
   - If user input is ever genuinely unavoidable (for example a quorum breach or provider quota failure), always present a structured **multiple-choice selection with a free-text option** (using `ask_question` / `AskUserQuestion` / `AskQuestion`, which adds the free-text `Other` input automatically; or numbered options with `(Recommended)` first plus a final free-text option when no picker tool exists).

5. **Initialize persistent run state (`council.py run init`):**

   ```text
   python3 HELPER run init --topic "<short-slug>" --question "<user question>" --plan-file /tmp/council-plan.json
   ```

   This creates `<run_dir>` under `~/.agents/orca-council/runs/<YYYYMMDD-HHMM>-<slug>-<4hex>/` with atomic `state.json` (tracking `state_revision`, `plan_revision`, and attempt history), `stage1/receipts/`, and `stage2/receipts/`. Capture an optional Git snapshot (`HELPER snapshot --repo <cwd> --base HEAD --out <run_dir>/pre-snapshot.json`) when inside a Git repo.

## Stage 1: File-first parallel blind fan-out

- Write one self-contained brief per worker (`<run_dir>/stage1/brief-<slot>.md`) containing:
  1. **Neutral question, constraints, and as-of date** close to the user's own words (omit host leaning, sibling scopes/conclusions, and model/agent identities).
  2. **Investigator Prompt Contract:**
     > Investigate `[uncertainty]` using `[source class and method]`. Leave `[exclusions]` out. Name the strongest rival explanation and an observation that would distinguish it. Actively seek evidence against your initial interpretation. Keep within the depth word ceiling (`quick` 400-600w, `standard` 800-1200w, `deep` 1200-1500w). For each decisive claim give numbered ID (`C1, C2, ...`), type (`fact|estimate|assumption|judgment`), `load_bearing` status, concrete source locator/date, uncertainty, and falsifier/reversal condition. Answer each shared decision question (`Q1..Qn`) concisely or state what remains unknown. Flag inaccessible evidence (including lack of web access) and one potentially missed issue.
  3. **File-first transport contract:** write the complete memo (for `deep` runs optionally ending with one fenced JSON block matching `HELPER schema memo-ledger`) to the exact absolute path from `state.json` (`slots.<slot>.memo_path`, e.g. `<run_dir>/stage1/<slot>.md`) **before** calling `orca orchestration send --type worker_done --report-path <memo_path>` (passing `--task-id`, `--dispatch-id`, and `--outcome succeeded`). Never include your own model or agent name in the memo.
  4. **Read-only project boundary:** explicitly state *"Writing your memo inside `<run_dir>` is allowed and expected. Do NOT create, edit, or delete any project files, and do not commit, push, or spawn workers."*
- Launch all Stage 1 workers in parallel in one shell command per `ORCA skills get orchestration --reference parallel-start`, saving each worker's stdout/stderr to `<run_dir>/stage1/receipts/<slot>.out` and `<slot>.err` (never `mktemp`).
- Immediately correlate receipts and persist `orca_run_id`, `task_id`, and `dispatch_id` atomically into `state.json`:

  ```text
  python3 HELPER run ingest-receipts --run-dir <run_dir> --stage stage1
  ```

  Inspect the output: if any expected slot has `missing`, `cutoff_or_empty`, `cutoff_or_invalid_json`, or `error`, check `ORCA orchestration worker-list --environment local` before retrying; never start a duplicate worker blindly.
- If the host owns a slot in `plan.slots`, write its memo to `slots.<host_slot>.memo_path` **completely blind** before reading any worker reply. End your turn so Orca wakes you as workers report back.

## Quorum, quota failures, retries, and mid-run replanning

- Check on-disk artifacts and quorum anytime (including after compaction or partial failure) with:

  ```text
  python3 HELPER run status --run-dir <run_dir>
  ```

  Only non-empty memos on eligible slots (`dispatched` / `completed`) count toward `quorum_met`; files on `failed`, `stopped`, `quota_blocked`, or `dropped` slots are surfaced separately under `unconfirmed_artifacts` so stub writes never fake quorum.
- **File-first inspection before acting:** If a worker escalates, times out, or drops `worker_done`, inspect `<memo_path>`, `ORCA orchestration worker-show --dispatch <id>`, and `ORCA orchestration worker-read --dispatch <id> --source transcript` first. Silence alone never proves exit.
- **Transient failure vs. provider quota limit (`usageLimitReached`):**
  - **Transient runtime error (after confirmed exit):** record the failure and allow at most 1 retry on the **same seat** using the persisted `task_id`:

    ```text
    ORCA orchestration worker-start --environment local --task <failed_task_id> --retry-of <dispatch_id> --json
    ```

  - **Provider quota limit (`usageLimitReached`):** do NOT retry the same quota-exhausted seat and NEVER silently switch providers or models. Record `--status quota_blocked`, report the exact error and reset time (`resetsAt` if provided), and present a **multiple-choice selection (with a free-text `Other` option)** so the user can choose in one click: degrade cleanly (for example 3-family -> 2-family peer rotation with host authoring blind), reassign the slot to another seat, or wait. Confirm worker stop (`ORCA orchestration worker-stop --dispatch <id>`) only after user choice.
- **Atomic mid-run replanning (`council.py run replan`):** After user approval to reassign or drop a slot, run:

  ```text
  python3 HELPER run replan --run-dir <run_dir> --reassign <slot>=<host|agent/model[:effort]> \
    [--blind true|false] --reason "<user-approved reason>"
  ```

  This allocates a fresh **attempt-specific memo path** (`stage1/<slot>-a<attempt>.md`) so delayed writes from an old attempt cannot collide, recomputes a zero-self-review `review_plan` (excluding replaced/failed families) and feasible `quorum`, bumps `plan_revision`, marks prior critiques stale, and discloses `lost_blindness` if `--blind false` (e.g. when the host already read a sibling memo before taking over a slot).
- **Quorum gate:** If `quorum_met` is false, record `--stage halted_quorum` (resumable), report the exact failure per slot, and present a **multiple-choice selection (with a free-text `Other` option)** to retry, replan, or continue degraded. If `quorum_met` is true with a dropped non-essential slot, proceed and name the missing coverage in the Decision Brief.

## Stage 2: Per-reviewer isolated anonymous critique (when enabled)

1. **Freeze labels and generate exact per-reviewer packets (`council.py stage2 prepare`):**

   ```text
   python3 HELPER stage2 prepare --run-dir <run_dir>
   ```

   This freezes one immutable `label_map` and per-run boundary nonce for the accepted Stage 1 memo set, groups accepted memos strictly by `plan.review_plan` edges (guaranteeing packet-level zero self-review on all independent edges), safely redacts explicit seat IDs without mangling URLs or ordinary words, writes one isolated packet file per reviewer (`<run_dir>/stage2/packet-<critique_id>.md`) containing ONLY that reviewer's assigned memos plus a tailored `research-critique` JSON schema for its exact `expected_memos`, and persists every critique binding (`plan_revision`, `expected_memos`, `packet_path`, `output_path`) into `state.json`.
   *(Note: packet filtering guarantees packet contents match `review_plan`; structural cross-family separation remains the primary defense since local workers share filesystem access.)*
2. **Dispatch fresh blind reviewers (default for external critics):**
   - For each external packet in `stage2 prepare` output, write a critique brief wrapping `packet_path` (never adding model or agent names) with the **Critic Prompt Contract**:
     > Preserve the single strongest supported insight per supplied memo (`strongest_insights`). Test each memo's pivotal inference against a rival explanation, stale inputs, and shared primary-source dependencies. For every flaw give `id`, `severity`, exact `memo` label, `target_claim`, `type`, concrete `evidence`, and the smallest decisive verification check (`suggestion`). Empty `findings` is valid if claims hold. Compare ONLY visible memo labels (never invent unseen peers; `cruxes: []` or internal trade-offs with `"counter"` are valid for single-memo review). Write your complete critique with **exactly one** `json` fenced block to `<output_path>` before calling `worker_done --report-path <output_path>`.
   - Launch external Stage 2 critics as **fresh blind workers** (parallel-start into `<run_dir>/stage2/receipts/<critique_id>.out`, then `HELPER run ingest-receipts --run-dir <run_dir> --stage stage2`). Reserve `orca orchestration send --to dispatch:<id>` for narrow Stage 3 follow-ups on the same author rather than Stage 2 blind critique.
   - If a packet has `reviewer_is_host: true` (e.g., 2-family peer rotation), write the host's critique of that outside-family packet to `<output_path>` and validate it identically.
3. **Validate deterministically against the frozen packet binding:**

   ```text
   python3 HELPER validate-review --schema research --run-dir <run_dir> --critique-id <critique_id> \
     --file <output_path> --agent <agent> --model <model> --effort <effort> \
     --out <run_dir>/stage2/<critique_id>-validated.json
   ```

   This rejects stale `plan_revision`, missing OR unseen extra memo labels in `strongest_insights`, findings targeting out-of-packet memos, and multi-JSON-block outputs, and qualifies every finding as `<critique_id>:<finding_id>` so colliding `F1` IDs across reviewers never overwrite each other.

## Stage 3: Targeted verification (conditional, cap 1 round)

Run only when Stage 2 flags a **load-bearing** claim as `Disputed` (or missing a decisive fact) AND that claim is checkable. Track findings by qualified ID (`<critique_id>:<finding_id>`). Verify directly via search/files/commands yourself, or send one narrow verification question via `orca orchestration send --to dispatch:<id>`. Never open an unbounded loop. Every `high`-severity finding MUST have an explicit disposition (verified, refuted, or carried as unresolved/deferred with reason into Stage 4).

Apply strict non-vote-counting Evidence Audit tiers:
- **`Verified`:** host checked the primary source/file/command in this run with an explicit date.
- **`Corroborated`:** two or more independently host-checked primary sources agree (repeated model citations of one source never count as corroboration).
- **`Disputed`:** conflicting primary sources or an unresolved `high` finding stands.
- **`Unverified`:** could not be checked (including when host or workers lack web access).

## Stage 4: Chair synthesis and Decision Brief

If `chair` is `host`, synthesize directly; if `chair` is a dedicated configured model, dispatch one final read-only synthesis worker (writing to `<run_dir>/chair-brief.md` before `worker_done --report-path` and tracking via `HELPER run record --chair-task-id ... --chair-dispatch-id ... --chair-status ...`) with the fenced anonymized memos, validated Stage 2 findings, and Stage 3 host-verified facts, then verify every citation yourself before presenting.

Apply the **Chair Prompt Contract & Anti-Majority Judicial Rule**:
- **Anti-majority rule:** an unrefuted, evidence-backed minority finding overrides repeated unsupported consensus.
- **Cross-memo contradiction & shared-source audit (mandatory in isolated `peer_rotation` runs):** explicitly compare all Stage 1 memos side-by-side to surface direct contradictions, shared hidden assumptions, and duplicate citations derived from one primary dataset before writing the verdict.
- **Traceability:** trace each shared decision question to claim IDs (`C#`) and host audit status, explain which Stage 2 objections survive and why, and state the exact factual threshold or user preference that flips the recommendation.

Compare the Git snapshot (`HELPER snapshot --compare`) if in a Git repo, de-anonymize the workflow ledger, mark `--stage completed` in `state.json`, and deliver one structured **Decision Brief**:

1. **Recommendation / Verdict:** direct, conditional answer tied to user constraints (never averaged into mush).
2. **Workflow ledger & disclosures:** stages executed, `(agent / model / effort / family)` per seat, and any disclosed overlaps (`host_chair_author_overlap`, `chair_author_overlap`, `chair_reviewer_overlap`, `single_family_review`, `lost_blindness`) or partial/quota failures.
3. **Where the council agrees:** high-confidence points supported by evidence across families.
4. **Where the council disagrees (Cruxes & Conditional Rules):** each real fault line, strongest case per side, and what evidence or preference flips the choice (preserve surviving minority dissents).
5. **Evidence audit:** concise table of load-bearing claims marked `Verified`, `Corroborated`, `Disputed`, or `Unverified` with dates and sources.
6. **Key risks and falsification triggers:** concrete observable conditions that would flip the recommendation.
7. **Suggested next steps:** bounded actions and any remaining user-only decisions.

## Worked example: `"should we buy gold under current economic climate"` (3 families)

1. **Stage 0 (Classify, lenses, plan & init):** Host applies the Deletion Test to define 2 disjoint lenses + 2 shared decision questions, states 3 concise default assumptions (3-5 year horizon, USD investor, hedge vs return goal) alongside the Workflow Plan from `council.py plan --topology hybrid --depth deep`, and proceeds immediately without pausing for approval:
   - `chair`: `host` (`antigravity / gemini-4-neon`, `google`, non-author).
   - `slot-1` (`researcher`, `codex / gpt-6.3-astra / high`, `openai`): Real-yield & macro-regime lens (10Y TIPS, Fed path, USD) + shared decision questions.
   - `slot-2` (`investigator`, `antigravity / claude-opus-5-5 / high`, `anthropic`): Sovereign demand, bear-case drawdown & opportunity-cost lens (central bank tonnage, geopolitical premia, T-bills/TIPS/equities) + shared decision questions.
   - `review_mode`: `peer_rotation` (`slot-1` reviewed by `anthropic`; `slot-2` reviewed by `openai` -- zero self-review).
   Host runs `council.py run init` to create `<run_dir>/state.json`.
2. **Stage 1 (Parallel blind fan-out):** Both workers write complete memos to `<run_dir>/stage1/slot-1.md` and `slot-2.md` before `worker_done --report-path`. Host runs `council.py run ingest-receipts --run-dir <run_dir> --stage stage1`.
3. **Stage 2 (Per-reviewer isolated critique):** Host runs `council.py stage2 prepare --run-dir <run_dir>` to freeze labels and generate one isolated packet + tailored schema per reviewer, dispatches fresh blind Stage 2 critics, and validates each output with `council.py validate-review --schema research --run-dir <run_dir> --critique-id <id>`.
4. **Stage 3 (Targeted verification, max 1 round):** Host directly checks any disputed load-bearing 10Y TIPS yield or central bank tonnage figure, recording explicit disposition for every `high` finding.
5. **Stage 4 (Chair synthesis):** Non-author host Chair runs the cross-memo contradiction & shared-source audit and delivers the Decision Brief with crux-based conditional allocation rules, verified Evidence Audit, and falsification triggers.
