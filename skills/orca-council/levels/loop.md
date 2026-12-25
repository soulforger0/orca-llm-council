# The Loop

Full cross-family workflow for high-stakes changes: auth, data models, concurrency, migrations, payments, or new systems. If the task is small, say so and offer an Ask or informal review instead. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

| Phase | Owner | Prevents |
|---|---|---|
| 0. Recon | Host alone | Asking questions the repo or search can answer |
| 1. Requirements | Host and user | Building the wrong thing |
| 2. Plan review | Host and `reviewer` | A plan that sounds good and breaks in practice |
| 3. Build and inspect (optional) | `builder` builds, cold `inspector` grades | Grading your own code |

**Ask the user at four checkpoints only:** confirming assumptions, settling requirements, signing off the reviewed plan, and approving the final diff if code was built. Preserve existing authorization: "plan this" stops after Phase 2; "plan and build this" authorizes Phase 3 without asking twice.

## Resolve roles and echo settings

Run once before Phase 2 (and again if authorship changes later):

```text
python3 HELPER roles --host-agent <agent> --host-model <model> [--host-effort <current_effort>] \
  [--reviewer <seat>] [--reviewer-effort <inherit|level>] \
  [--builder <seat>] [--builder-effort <inherit|level>] \
  [--inspector <seat>] [--inspector-effort <inherit|level>] \
  [--tiebreaker <seat>] [--tiebreaker-effort <inherit|level>]
```

Echo the resolved lineup and tunables in one block before starting:

| Tunable | Default | Meaning |
|---|---|---|
| `plan` / `PLAN_FILE` | `PLAN.md` | Plan file carried through every phase |
| `log` / `LOG_FILE` | `PLAN-REVIEW-LOG.md` | Append-only record of rounds, models, verdicts, dispositions, and proof |
| `rounds` / `MAX_ROUNDS` | `5` | Completed plan-review round cap |
| `reviewer` / `reviewer_effort` | `HELPER roles` | Seat and reasoning effort reviewing the plan (never host family unless only 1 family exists) |
| `builder` / `builder_effort` | `host` | Seat and reasoning effort implementing the plan (`host` or delegated Orca worker) |
| `inspector` / `inspector_effort` | `HELPER roles` | Fresh seat and reasoning effort inspecting final code (never builder family; cold 3rd family preferred) |
| `tiebreaker` / `tiebreaker_effort` | `HELPER roles` | Seat and reasoning effort for cap tie-breaks and `/orca-council challenge` |
| `with both` | `off` | Two independent guests review the plan in parallel |
| `research` | proportionate | `none`, `web`, or explicit opt-in `deep` |
| `mode` | `full` | `full` runs Phases 0 to 3; `review` starts from an existing `PLAN_FILE` |
| `inspect` | `on` | `off` only on explicit user opt-out (recorded in `LOG_FILE`) |
| `MAX_FIX_ROUNDS` | `2` | Bounded build-fix attempts |
| `MAX_INSPECTION_ROUNDS` | `2` | Initial inspection plus one reinspection after fixes |
| `PROOF_CMD` | derived from repo/plan | Agreed verification command(s) |

If `cold_inspector` is false or `same_family` is non-empty, state that plainly up front.

---

## Phase 0: Recon

Inspect relevant code, dependencies, callers, shared state, existing `CONTEXT.md` / `CONTEXT-MAP.md`, and ADRs before asking the user anything. For greenfield work, research prior art, a default stack with one alternative, and the 3 to 5 common failure modes.

- `research=none`: local code and knowledge.
- `research=web`: targeted web searches.
- `research=deep`: multi-agent research only after explicit user opt-in on 3 to 5 concrete questions. Save the research brief to a file and cite it.

End Phase 0 with **one batched assumptions ledger** (Checkpoint 1):

```markdown
## Assumptions
Confirm or correct in one pass. Unmarked items are treated as confirmed.
1. <assumption>. Source: <file path / doc / search result>
```

---

## Phase 1: Requirements and locked plan

Track unresolved decisions in two tiers: expensive to reverse (security, schema, migrations, external contracts) and cheap to change later. Ask only decisions that change the outcome, giving one committed recommendation, why it matters, and the cost of guessing wrong. Batch independent questions and offer "accept all remaining recommendations".

Maintain domain terminology lazily with [../formats/CONTEXT-FORMAT.md](../formats/CONTEXT-FORMAT.md) and record expensive-to-reverse trade-offs with [../formats/ADR-FORMAT.md](../formats/ADR-FORMAT.md).

Write `PLAN_FILE` containing:

- goal and observable acceptance criteria;
- concrete architecture, contestable decisions, trade-offs, and non-goals;
- confirmed assumptions with sources and residual risks;
- verification: exact `PROOF_CMD`, expected outputs, and real-input checks (not only toy samples).

Initialize append-only `LOG_FILE` with roles, requested models and efforts, scope, authorization, and round caps. With `mode=review`, load the supplied `PLAN_FILE`, fill material gaps only, and move straight to Phase 2.

---

## Phase 2: Independent plan review

Every plan review round runs read-only in `--worktree current` with pre/post `HELPER snapshot` checks and structured JSON output.

1. **Snapshot baseline:**

   ```text
   python3 HELPER snapshot --repo <repo> --base HEAD --out <run_dir>/pre-review-r<N>.json
   ```

2. **Write the review brief** (`<run_dir>/review-r<N>.md`) containing the absolute path to `PLAN_FILE`, relevant repo files, settled constraints, and this exact output contract:

   > Read-only plan review. Do not modify, create, or delete files, do not run mutating commands, and do not commit or push.
   > Return a single JSON object (inside a `json` fenced block) matching this exact schema:
   > `{"verdict": "APPROVED|REVISE|BLOCKED", "summary": "...", "findings": [{"id": "F1", "severity": "high|medium|low", "path": "...", "evidence": "...", "fix": "..."}], "coverage": ["..."], "limitations": ["..."]}`
   > Use `APPROVED` only when no unresolved `high` or `medium` defects remain.

3. **Dispatch the reviewer:**
   - Round 1: `ORCA orchestration worker-start --environment local --spec-file <run_dir>/review-r1.md --worktree current --task-title "Council Plan Review r1" <reviewer_worker_flags> [--keep-open] --json`
   - Rounds 2..`MAX_ROUNDS`: continue the same reviewer via `ORCA orchestration send --to dispatch:<reviewer_dispatch_id> --type dispatch --subject "Plan review round <N>" --body-file <run_dir>/review-r<N>.md --json` with your finding-by-finding dispositions and the updated `PLAN_FILE`.
4. **Verify boundary and schema:**
   - Run `HELPER snapshot --compare` to confirm zero workspace writes by the reviewer.
   - Save the reviewer's reply to `<run_dir>/review-r<N>-out.md` and validate it deterministically:

     ```text
     python3 HELPER validate-review --file <run_dir>/review-r<N>-out.md --plan <PLAN_FILE> --agent <agent> --model <model> --effort <effort> --out <run_dir>/review-r<N>-validated.json
     ```

   - Never treat malformed JSON, an error, `BLOCKED`, or an `APPROVED` payload with `high`/`medium` findings as approval. Append the full verdict, findings, coverage, limitations, and dispositions to `LOG_FILE`.
5. **Arbitrate:**
   - `APPROVED`: proceed to approval verification.
   - `REVISE`: verify each finding against code and requirements. Update `PLAN_FILE` for warranted findings (updating every passage that states a superseded behavior, including acceptance criteria) and reject unsupported findings with evidence. Send the next round.
   - `BLOCKED` or worker error: surface the missing evidence or operational failure immediately. Never switch seats silently.
6. **Optional modes:**
   - **`with both`:** launch two different-family reviewers in parallel on Round 1; on later rounds include the other reviewer's open objections in each brief. Stop when both approve or at `MAX_ROUNDS`.
   - **Tie-break at cap:** if stalled on a technical point at `MAX_ROUNDS`, run one blind read-only call to `tiebreaker` ("Position A" vs "Position B" plus evidence) and present its analysis beside both positions.
7. **Verify SHA-256 plan binding** before Checkpoint 3:

   ```text
   python3 HELPER verify-approval --plan <PLAN_FILE> --approval <approved-validated.json>
   ```

   If `PLAN_FILE` changed after approval, re-review before building. If the user explicitly chooses to proceed unreviewed, log that override and never label the plan approved.

**Checkpoint 3 (Plan sign-off):** present the reviewed plan, improvements made, unresolved points, and remaining limitations. If building is not already authorized, ask for sign-off and confirm who builds.

---

## Phase 3: Build and cold inspect

1. **Capture pre-build commit** (`BASE_COMMIT=$(git rev-parse HEAD)`) and snapshot via `HELPER snapshot`.
2. **Build:**
   - If `builder` is `host`, implement directly in the current workspace while preserving unrelated changes.
   - If `builder` is delegated, follow [hand-off.md](hand-off.md) in an isolated `--worktree new-child --name council-build-<slug>` carrying the approved `PLAN_FILE` and `PROOF_CMD`.
3. **Host verification:** read all changed and untracked files yourself, check that tests verify acceptance criteria rather than echoing bugs, and run `PROOF_CMD` yourself. Never rely on a builder's self-report.
4. **Cold inspection** (unless `inspect=off`, which must be logged):
   - Re-verify role separation: if the host took over coding from a delegated builder, re-run `HELPER roles --builder host` so the inspector is still a family that did not write the code.
   - Capture the exact build snapshot:

     ```text
     python3 HELPER snapshot --repo <build_repo> --base <BASE_COMMIT> --out <run_dir>/inspect-r<N>-snap.json
     ```

   - Launch a **fresh** read-only Orca worker for `inspector` (never reuse the plan reviewer's or builder's dispatch!) with the approved `PLAN_FILE`, `BASE_COMMIT`, changed/untracked manifest, and the structured JSON review contract.
   - Verify pre/post `HELPER snapshot` is unchanged and run `HELPER validate-review` on the inspector's output. Log every finding and disposition in `LOG_FILE`.
   - For accepted findings: fix them, update `PLAN_FILE` if the contract changed, re-run `PROOF_CMD`, and run a **fresh** reinspection (up to `MAX_INSPECTION_ROUNDS=2`). Any code edit invalidates an earlier inspection.
5. **Checkpoint 4 (Final delivery):** report final diff summary, `PROOF_CMD` output, inspection coverage, unresolved findings, deviations, and rounds used. Leave commit and push for the user unless already authorized.
