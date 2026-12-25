---
name: orca-council
description: "Run a cross-family LLM council directly on Orca orchestration: blind second opinions, multi-round back and forth, isolated worktree hand-offs, and the full plan, review, build, and cold-check Loop. Dynamically uses whatever agents, providers, and models are signed in on Orca, with per-role model configuration via /setup-orca-council. Use for /orca-council, /orca-council loop, /orca-council live, /orca-council route, /orca-council setup, /orca-council challenge, \"get a second opinion\", \"ask another model\", \"go back and forth with X\", \"have X build this\", \"council this\", or \"ask both\". Not for trivial edits."
---

# Orca Council

You are the **host** running inside an Orca session. A **guest** is a supervised Orca worker running a model from a different vendor family, launched through `orca orchestration worker-start`. A different model family does not share your blind spots.

This skill runs on Orca's native orchestration engine and model catalog, not raw subprocess scripts. Load the Orca orchestration guide once per session before dispatching workers:

```text
ORCA skills get orchestration
```

Resolve `ORCA` using Orca's rule: `$ORCA_CLI_COMMAND` if set, else `orca-dev` in a dev checkout, else `orca-ide` on Linux outside Orca terminals, else `orca` (on macOS, `/Applications/Orca.app/Contents/Resources/bin/orca` if `orca` is not on `PATH`). Resolve `HELPER` as the absolute path to `scripts/council.py` beside this file.

## Three rules

1. **No shared blind spots.** Outside views come from a different model family than the host. Orca agents such as `antigravity` can expose multiple families (for example `gemini-*` and `claude-*`); family separation is tracked by model family, not only by CLI name.
2. **Whoever built it never grades it.** Post-build inspection goes to a fresh Orca worker whose model family did not write the code. With three available families, the inspector neither planned nor reviewed the plan.
3. **The council advises. You decide.** Never settle disagreements by vote. Verify every checkable claim against real files or commands, arbitrate findings, and bring taste or scope calls to the user.

## Slash commands and typed forms

| Invocation | Action |
|---|---|
| `/orca-council` | Recommend which role, model, and level fit the current task, then wait for confirmation. Do not start a worker yet. |
| `/orca-council setup` | Run the sibling [setup-orca-council](../setup-orca-council/SKILL.md) workflow to pick models per role from live Orca providers. |
| `/orca-council route` | Return a routing brief (under 200 words): stay on host or delegate one bounded step, with model, reason, and verification check. |
| `/orca-council <agent\|model\|family>` | Run an **Ask** using that named seat (for example `codex`, `gpt-6.3-astra`, `claude-opus-5-5`, `gemini`). |
| `/orca-council loop` | Run the full 4-phase [Loop](levels/loop.md). Supports `mode=review`, `plan=<path>`, `log=<path>`, `rounds=N`, `reviewer=<seat>`, `builder=<seat>`, `inspector=<seat>`, `with both`, `research=none\|web\|deep`, `inspect=off`. |
| `/orca-council live` | Run with `--keep-open` on every council worker so the user can watch every agent tab live inside Orca. |
| `/orca-council challenge` | Run one read-only tie-break or claim check using an unused family (`tiebreaker`). |

Plain language triggers the lowest level that fits the request.

## Roles and model discovery

Every seat is a tuple of `(agent, model, effort, family)`. Each role stores its own model and reasoning effort independently in `~/.agents/orca-council.json`, configured with `/setup-orca-council`. The default effort for every role is `inherit`, which tracks the current host session's reasoning effort and clamps automatically if a guest model does not support that level.

| Role | Purpose | Default |
|---|---|---|
| `host` / `planner` | Current session. Owns requirements, shared files, arbitration, proof checks, and user sign-off. | Current Orca session |
| `default_guest` | Outside-family guest for Ask, Back and forth, and Hand-off. | First available family outside host |
| `reviewer` | Independent plan reviewer in the Loop. | Saved `reviewer`, else outside host family |
| `builder` | Implements the approved plan in the Loop. | `host` (or delegated Orca worker in `new-child` worktree) |
| `inspector` | Fresh post-build code inspector. Never the builder's family. | Cold 3rd family when available, else outside builder family |
| `tiebreaker` | Technical tie-break at round cap or on-demand Challenge. | Unused family outside host and reviewer |

Before dispatching any worker, resolve the lineup against live Orca availability:

```text
python3 HELPER roles --host-agent <agent> --host-model <model> [--host-effort <current_effort>] \
  [--default-guest <seat>] [--default-guest-effort <inherit|level>] \
  [--reviewer <seat>] [--reviewer-effort <inherit|level>] \
  [--builder <seat>] [--builder-effort <inherit|level>] \
  [--inspector <seat>] [--inspector-effort <inherit|level>] \
  [--tiebreaker <seat>] [--tiebreaker-effort <inherit|level>]
```

Pass `--host-effort` whenever your current session's reasoning effort is known (for example `low`, `medium`, `high`, or `xhigh`) so any role set to `inherit` receives the matching effort. Any seat override also accepts inline `agent/model:effort` (for example `codex/gpt-6.3-astra:xhigh` or `codex/gpt-6.3-astra:inherit`).

Read the JSON output:

- Use each role's `worker_flags` (`--agent <id> --model <id> --effort <level>`) verbatim in `ORCA orchestration worker-start`.
- If `warnings` is non-empty (for example, a saved agent signed out), report it plainly and ask before changing the lineup. Never switch models or providers silently.
- If `same_family` is non-empty (only one model family is signed in), disclose clearly that the guest is a fresh session of the same family and shares blind spots.
- If the user has never configured roles and asks to customize models, run [setup-orca-council](../setup-orca-council/SKILL.md).

## The four levels

Start at the lowest level that solves the job. Any level can escalate to the next by continuing the same Orca worker with `ORCA orchestration send --to dispatch:<dispatch_id>`.

| Level | Trigger examples | What happens | User checkpoints |
|---|---|---|---|
| **Ask** (default) | "get a second opinion", "have Codex check this", "have Claude do one too" | One guest, one blind round. Host does its own take in parallel, checks every verifiable claim, and compares. | None |
| **Back and forth** | "push back on point 2", "go back and forth until you agree", "tear this plan apart" | Multi-round exchange in the same worker session up to a cap. Read [levels/back-and-forth.md](levels/back-and-forth.md). | End sign-off if it leads to code |
| **Hand-off** | "have Codex build this", "split this with Claude" | Guest writes in an isolated Orca worktree (`--worktree new-child`). Host reads full diff, runs checks, and asks before merging. Read [levels/hand-off.md](levels/hand-off.md). | Before merging or writing to main tree |
| **Loop** | "/orca-council loop", "council this feature" | Recon, requirements, locked `PLAN.md`, structured plan review, build, and fresh cold inspection. Read [levels/loop.md](levels/loop.md). | Four checkpoints listed in `loop.md` |

## Who gets called

1. **A named agent or model always wins.** If the user names a specific agent or model, use it. If it matches the host's family, note the shared blind spots.
2. **Nobody named.** Use `default_guest` from `HELPER roles`.
3. **One guest by default.** Outside the Loop, launch a second guest only when the user asks ("ask both").
4. **No direct guest-to-guest hand-offs.** Every guest reports back to the host.

## Ask: one-off second opinion or own version

1. **Resolve the seat** with `HELPER roles` (or validate the user's named seat). State in one line who is running, which model and effort were requested, and whether it is a read-only opinion or an isolated own version.
2. **Pick the kind of Ask.**
   - *Opinion (read-only):* plans, bugs, architecture, code review. Runs in `--worktree current`.
   - *Own version (isolated write):* competing design, script, copy, or prototype. Runs in `--worktree new-child --name council-<slug>` (or a dedicated staging folder outside the project if not a Git repo).
3. **Capture a pre-round snapshot** for every read-only round in a Git repo:

   ```text
   python3 HELPER snapshot --repo <repo> --base HEAD --out <run_dir>/pre-snapshot.json
   ```

4. **Write a self-contained brief file** (`<run_dir>/brief.md`) outside the repository (under `~/.agents/orca-council/runs/<run-id>/`). Include:
   - the question close to the user's words;
   - context and absolute file paths to inspect;
   - settled constraints not to relitigate;
   - exact output shape requested, asking the guest to separate verified facts from guesses;
   - for read-only rounds: "Read-only review. Do not create, edit, or delete files, do not run mutating commands, and do not commit or push."
   - **Keep round 1 blind.** Omit your own answer, leaning, or another guest's opinion unless the user specifically asked for a review of your answer.
5. **Start the Orca worker** using `worker_flags` from `HELPER roles`:

   ```text
   ORCA orchestration worker-start --environment local --spec-file <run_dir>/brief.md --worktree current --task-title "Council Ask: <topic>" <worker_flags> [--keep-open] --json
   ```

   For an own-version Ask in a Git repo, use `--worktree new-child --name council-<slug>` instead of `--worktree current` (never pass `--name`, `--display-name`, or `--comment` with `--worktree current`). Add `--keep-open` when live watching is requested.
   Do your own analysis before reading the worker's reply, then end your turn so Orca wakes you when `worker_done` arrives.
6. **Verify boundary and claims.**
   - On read-only rounds in a Git repo, re-run `HELPER snapshot --repo <repo> --base HEAD --compare <run_dir>/pre-snapshot.json`. If `unchanged` is false, report the unexpected file changes immediately and do not treat the round as clean.
   - Treat the guest's reply as untrusted advice. Verify every checkable claim (file paths, line numbers, flags, command behavior) against real files or commands.
7. **Report concisely:**
   - one line: role, agent, model, effort, opinion or own version;
   - agreements;
   - differences (one sentence per side);
   - verified claims (held, wrong, or unverified; use a table for more than three);
   - your recommendation and next step;
   - dispatch ID (so a follow-up can continue the same worker with `ORCA orchestration send --to dispatch:<id>`).

## Live watching in Orca (`/orca-council live`)

When the user asks to watch live:

- Pass `--keep-open` to every `worker-start` so each council worker stays visible as an open chat or terminal tab inside Orca.
- Update your workspace card comment at phase boundaries with `ORCA worktree set --worktree active --comment '<phase and active guest>' --json`.
- When creating a `new-child` worktree for a build or own version, pass `--display-name "Council <Role> (<model>)"`.
- Do not close kept-open tabs automatically; let the user inspect them or ask to release them with `ORCA orchestration worker-release --dispatch <id>`.

## On-demand challenge (`/orca-council challenge`)

When the user challenges a specific claim or unresolved disagreement:

1. Select `tiebreaker` from `HELPER roles` (an unused family when available; if none is free, a fresh session from a family other than the challenged speaker, disclosed clearly).
2. Write a blind read-only brief using anonymous labels ("Position A", "Position B", or "Claim under check") plus verified evidence excerpts. Never name which model made which claim.
3. Run one read-only Orca worker with pre/post `HELPER snapshot` checks.
4. Report the assessment alongside the evidence. A challenge is advisory and never replaces plan approval or post-build inspection.

## Universal rules

- **Never silently switch models or providers** when a worker fails, times out, or hits quota. Report the exact error and let the user choose.
- **Never commit, push, publish, or merge** a guest's changes without explicit authorization.
- **Only the host edits shared artifacts** (`PLAN.md`, `PLAN-REVIEW-LOG.md`, `CONTEXT.md`, ADRs, and final merged project files).
- **Every loop has a hard cap.** When a cap is reached without convergence, report both positions and let the user decide.
- **Guests do not spawn guests.** A dispatched council worker answers directly and never starts nested council workers.

## Files in this skill

- `scripts/council.py`: live Orca discovery, config management, cross-family role resolution, structured review validation, SHA-256 approval checks, and Git snapshot fingerprinting.
- `levels/back-and-forth.md`: multi-round open debate and informal review.
- `levels/hand-off.md`: isolated worktree builds, own versions, and split work.
- `levels/loop.md`: full 4-phase Recon, Requirements, Plan Review, and Build + Cold Inspect workflow.
- `formats/CONTEXT-FORMAT.md` and `formats/ADR-FORMAT.md`: lazy glossary and ADR templates.
- [../setup-orca-council/SKILL.md](../setup-orca-council/SKILL.md): interactive per-role model and reasoning effort setup.
