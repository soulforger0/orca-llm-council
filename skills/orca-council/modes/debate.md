# Debate

Multi-round adversarial exchange with the same Orca council worker (or two critics when requested). Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Two forms exist:

- **Open debate:** push back on an argument, investment thesis, strategy choice, or hypothesis until you converge or hit the round cap.
- **Formal critique:** have `critic` attack a plan, RFC, memo, or design with structured findings and a validated verdict (`APPROVED`, `REVISE`, or `BLOCKED`).

## Continuing the same Orca worker

Reuse the `dispatch_id` from round 1 so the guest keeps full prior context:

```text
ORCA orchestration send --to dispatch:<dispatch_id> --type dispatch --subject "Round <N>" --body-file <run_dir>/round-<N>.md --json
```

Then end your turn so Orca wakes you on reply. Never start a duplicate worker for the same round unless `ORCA orchestration worker-show --dispatch <dispatch_id>` confirms the previous worker exited. If a fresh worker is required, include settled points and open objections in the new brief.

Write each round's message with concrete evidence:

- state what you accepted and revised, one line each;
- for every objection you reject, give concrete evidence (data, source, file and line, or logical counterexample);
- ask the one or two questions that would actually change your mind.

Never soften a disagreement to manufacture convergence.

## Open debate

Use for "go back and forth on this", "push back on point 2", or "debate the bull vs bear case".

- **Seat:** continues an existing Ask worker, or uses `default_guest` (or `critic` if user asked for an adversarial challenge) from `HELPER roles`. No `<seat>` argument required.
- **Cap:** 3 rounds unless the user sets `rounds=N`.
- **Progress:** report one line per round stating what changed and what remains disputed.
- **Stop conditions:**
  - convergence reached: report what changed along the way and the final position;
  - cap reached: list each open disagreement with both positions and their evidence;
  - value, risk-preference, or scope call: stop immediately and hand the decision to the user.

## Formal critique

Use for "tear this proposal apart", "red-team this investment memo", or "review this design doc before I share it".

- **Seat:** `critic` from `HELPER roles` (distinct family from host).
- **Cap:** 5 rounds unless the user sets `rounds=N`.
- **Round 1 brief contract:** ask `critic` to stay read-only and return **exactly one** JSON object inside a `json` fenced block matching (`python3 HELPER schema debate-critique`):

  ```json
  {
    "verdict": "APPROVED|REVISE|BLOCKED",
    "summary": "Short overall assessment",
    "findings": [
      {
        "id": "F1",
        "severity": "high|medium|low",
        "target": "Section, claim, or file:line",
        "evidence": "Concrete flaw or counter-evidence",
        "suggestion": "Specific fix or test"
      }
    ],
    "coverage": ["What was actually checked"],
    "limitations": ["What could not be verified"]
  }
  ```

- **Validate every round deterministically:**

  ```text
  python3 HELPER validate-review --file <run_dir>/critique-r<N>-out.md --agent <agent> --model <model> --effort <effort> --out <run_dir>/critique-r<N>-validated.json
  ```

  `APPROVED` with any unresolved `high` or `medium` finding is rejected automatically, and outputs containing multiple fenced JSON blocks are rejected so quoted examples cannot shadow the verdict. Never treat worker errors, malformed output, or `BLOCKED` as approval.
- **Arbitrate:** accept findings that hold, reject weak findings with evidence, revise the artifact/position, and send the next round until `APPROVED` or `MAX_ROUNDS`.

## Two critics (`with both`, when asked)

1. Launch `researcher` and `critic` (two distinct outside families) in parallel in one shell command (`ORCA skills get orchestration --reference parallel-start`) with the same blind brief.
2. Revise with what holds from both replies.
3. On subsequent rounds, include the other critic's open objections in each follow-up brief so they can test each other's reasoning.
4. End when both approve or when the total round cap is reached, listing remaining objections by seat.

## Blind tie-break at cap

If a debate stalls at the round cap on an objective or technical point (never pure taste or risk appetite), offer one blind read-only call to `challenge` resolved with actual participants via `HELPER roles --host-agent <agent> --host-model <model> --used-families <families> --challenged-family <speaker_family>`. Present both positions anonymously as `Position A` and `Position B` with evidence (fenced as untrusted data), then report the tie-breaker beside both sides for the user's decision.
