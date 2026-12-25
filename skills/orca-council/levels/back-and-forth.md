# Back and forth

Multi-round conversation with the same Orca council worker. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Two forms exist:

- **Open back and forth:** work through a design, trade-off, or bug together.
- **Informal review:** have a guest attack a draft, diff, or idea and issue `VERDICT: APPROVED` or `VERDICT: REVISE`.

For a **plan file that code will be built from**, use the plan-bound review in [loop.md](loop.md) (`mode=review`) instead so approval is bound to the plan's SHA-256 hash.

## Continuing the same Orca worker

Keep the `dispatch_id` returned by `ORCA orchestration worker-start`. Send follow-up rounds to that exact worker so it retains prior context:

```text
ORCA orchestration send --to dispatch:<dispatch_id> --type dispatch --subject "Round <N>" --body-file <run_dir>/round-<N>.md --json
```

Then end your turn so Orca wakes you on reply. Never start a duplicate worker for the same round unless the prior worker exited or was lost (check `ORCA orchestration worker-show --dispatch <dispatch_id>` first). If you must start a fresh worker, include a concise summary of settled points and open disputes in the new brief.

Write every follow-up brief with concrete evidence:

- state what you accepted and changed, one line each;
- for every point you reject, give the file path, line number, or command output backing your position;
- ask the one or two questions that would change your mind.

Do not soften rejections to manufacture agreement.

## Open back and forth

Use for "go back and forth with Codex on this", "push back on its second point", or "keep debating until you agree".

- **Cap:** 3 rounds unless the user sets `rounds=N`.
- **Progress:** report one line per round stating what changed and what remains open.
- **Stop conditions:**
  - agreement reached: summarize what changed and the final position;
  - cap reached: list each unresolved point with both positions;
  - taste or scope disagreement: stop immediately and ask the user.

If the discussion turns into implementation ("have it build this now"), escalate to [hand-off.md](hand-off.md) in a new isolated `--worktree new-child` rather than letting a read-only worker write in `--worktree current`.

## Informal review

Use for "have Claude tear this design apart" or "review this diff quickly".

- **Cap:** 5 rounds unless the user sets `rounds=N`.
- **Round 1 brief requirements:** ask the guest to inspect specific paths, stay read-only, cite concrete flaws (location, defect, confidence, one-line fix), and end with exactly one line: `VERDICT: APPROVED` or `VERDICT: REVISE`.
- **Boundary check:** run `HELPER snapshot --compare` after every round in a Git repo to confirm zero files were modified.
- **Each round:**
  1. Treat missing or unclear verdicts as `REVISE`. Treat worker failures as failures, never as approval.
  2. On `APPROVED`, report what improved and how many rounds ran.
  3. On `REVISE`, arbitrate each finding against evidence, revise where warranted, and send the next round brief referencing the updated path and your dispositions.
- **At cap without approval:** present each open objection and your response so the user breaks the tie.

## Two guests (`with both`, only when asked)

1. **Round 1:** launch both guests in parallel in one shell command (follow `ORCA skills get orchestration --reference parallel-start`), each with the same blind brief.
2. **Arbitrate:** revise using what holds from both replies.
3. **Later rounds:** send each worker the updated artifact plus the other guest's open objections so they can evaluate each other's points.
4. **Stop:** end when both approve or when the total round cap is reached, listing open points by guest.

## Technical tie-break by a third family

When a review stalls at the cap on a technical question (never taste or scope), offer one blind read-only call to `tiebreaker` from `HELPER roles`. Wait for the user's yes outside the Loop. Present the two positions anonymously as "Position A" and "Position B" with evidence, then report the tie-breaker beside both positions for the user's decision.
