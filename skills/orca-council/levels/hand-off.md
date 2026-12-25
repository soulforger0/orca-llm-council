# Hand-off

A guest builds something in an isolated workspace and you verify it before anything enters the main workspace. Read [../SKILL.md](../SKILL.md) first; all of its rules apply here.

Three shapes:

- **Own version:** both host and guest make competing versions of the same deliverable for side-by-side comparison.
- **Build from spec:** guest implements a scoped spec while host reviews and tests. For an approved `PLAN.md` in a Git repo, use [loop.md](loop.md) Phase 3 so the plan SHA-256 and snapshot gates apply.
- **Split:** host and guest each own disjoint files and build in parallel.

## Isolation and user approval rules

| Target workspace | Ask user first? |
|---|---|
| New isolated Git worktree (`--worktree new-child --name council-<slug>`) | No, when building is already authorized. |
| Staging folder outside the project (non-Git folder workspace) | No, when building is already authorized. |
| Merging or copying guest changes into the main workspace | **Yes**, after your verification, unless the user explicitly asked you to merge on green checks. |
| Letting a guest write directly into `--worktree current` | **Yes, every time.** Prefer `new-child` instead. |

## Before starting the worker

1. **Record the baseline commit and status:**

   ```text
   python3 HELPER snapshot --repo <repo> --base HEAD --out <run_dir>/baseline.json
   ```

   Never stash, revert, or overwrite uncommitted user work to create a clean tree.
2. **Define path ownership.** For a split, list the exact paths owned by the guest and the paths owned by the host. Two writers must never touch the same file.
3. **Write a self-contained build brief** (`<run_dir>/build-brief.md`):
   - goal, spec or plan path, and relevant existing patterns;
   - explicit in-scope and out-of-scope boundaries;
   - exact deliverables and verification command(s);
   - constraints: "Work only inside your assigned worktree. Do not commit, push, install global packages, or edit files outside scope. Finish with what you changed, what you verified, what remains unfinished, and any open uncertainties."
4. **Announce in one line** which agent, model, and effort is building what, and in which worktree.

## Start the worker

Resolve `worker_flags` with `HELPER roles`, then launch in an isolated child worktree:

```text
ORCA orchestration worker-start --environment local --spec-file <run_dir>/build-brief.md --worktree new-child --name council-<slug> --display-name "Council Build (<model>)" --task-title "Council Hand-off: <topic>" <worker_flags> [--keep-open] --json
```

While the worker runs, finish your own version (for own-version Ask) or your own split paths. End your turn to let Orca wake you on `worker_done`.

## Verify when the worker finishes

1. **Handle failure honestly.** If the worker failed, timed out, or escalated, inspect `ORCA orchestration worker-show` and `worker-read`, report the exact state, and stop.
2. **Read every changed and untracked file** in the guest's worktree. Run `HELPER snapshot --repo <guest_worktree> --base <base_commit>` so staged, unstaged, deleted, and untracked files are all accounted for. Never trust the worker's summary alone.
3. **Run verification commands yourself** against the guest's worktree.
4. **Fix loop (cap: `MAX_FIX_ROUNDS=2`).** If checks fail or defects appear, send a short, concrete fix brief to the same worker via `ORCA orchestration send --to dispatch:<dispatch_id>`. After 2 fix rounds, either finish remaining fixes yourself (logging authorship) or report gaps to the user.
5. **Integrate only after approval.** Present the diff summary and proof output. After user sign-off (or existing merge authorization), bring only the reviewed files into the target workspace, verify no unintended edits landed, and release the child worker when finished unless the user wants it kept open.

## Post-build check by another family

Whoever wrote the code must not be the only family checking it:

- If a guest built it, you inspect it as above. With three families available, offer a cold third-family inspection in one line before starting it.
- If you built it, launch a fresh read-only Orca worker from `inspector` (`HELPER roles`) with the spec, base commit, and full diff. Fix or reject each finding with reasons; at most one re-check after fixes.

## Own versions side by side

Finish your own version before inspecting the guest's. Present both in the same format, clearly labeled by model, noting concrete differences and weaknesses of each (including yours). Give your pick and reason, and leave the choice to the user.

## Final status line

Lead the final report with exactly one status:

- **Done and checked:** what was built, commands run, and passing results.
- **Done with gaps:** what passes, what failed or was finished by host, and what remains.
- **Needs a new plan:** where implementation disproved the spec, and stop.
- **Failed:** exact failure and workspace state.
