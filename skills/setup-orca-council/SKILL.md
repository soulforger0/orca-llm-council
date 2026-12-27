---
name: setup-orca-council
description: "Configure each Orca Council role's model and reasoning budget (effort) individually (default_guest, researcher, critic, chair) based on the providers and models currently signed in on Orca. Writes ~/.agents/orca-council.json after validating every choice against live Orca models. Use for /setup-orca-council, /orca-council setup, \"setup council models\", \"configure orca council\", or changing council role models or reasoning effort."
---

# Setup Orca Council

Configure `~/.agents/orca-council.json` so [orca-council](../orca-council/SKILL.md) uses your chosen Orca agent, model, and reasoning budget (effort) independently for every council role.

Static roles (`default_guest`, `researcher`, `critic`, `chair`) configure **eligible flagship seats and job-level effort budgets** -- never topic personas. In Research mode, the host frames one clean Stage 0 question, every active family spawns a fresh flagship planner worker to generate its own topic planner JSON, and each family immediately runs its own **one-level-lower research model** (auto-stepped down from live Orca, or explicitly pinned per family via `research_models`) on its Stage 1 research slots.

Resolve `HELPER` as the absolute path to `../orca-council/scripts/council.py` relative to this file.

## Steps

### 1. Discover live Orca agents, models, and supported efforts

Run live discovery against Orca:

```text
python3 HELPER discover
```

If Orca reports `runtime_access_denied`, re-run the command with escalated permissions outside the sandbox. Never guess or hardcode model IDs or effort values that `discover` did not return.

Present a concise catalog summary showing:

- every signed-in agent, its models, inferred vendor family (`openai`, `anthropic`, `google`, `deepseek`, `xai`), and each model's exact supported efforts (for example `low, medium, high, xhigh, max`);
- any signed-out or unavailable agents (for example `claude: The provider account is signed out`), noting when another agent such as `antigravity` exposes multiple families (such as `gemini-*` and `claude-*`).

If no agents have available models, tell the user which Orca provider to sign in to and stop.

### 2. Inspect current configuration and preview effective plans across two hosts

Run these commands to inspect saved settings AND preview how `plan` resolves them on both the **current host** and one **alternate host** from another available vendor family (when 2+ families exist):

```text
python3 HELPER config show
python3 HELPER roles --host-agent <current_agent> --host-model <current_model> [--host-effort <current_effort>]
python3 HELPER plan --host-agent <current_agent> --host-model <current_model> [--host-effort <current_effort>] --topology hybrid --depth standard
# When 2+ families exist, also preview one representative alternate host from another family:
python3 HELPER plan --host-agent <alt_agent> --host-model <alt_model> [--host-effort <current_effort>] --topology hybrid --depth standard
```

Show a single table of all four configurable roles with their saved vs. effective `(agent / model / effort / family)`, a compact **Research Tier Step-Down** table from `config show`'s `research_models_preview` (showing each available family's flagship planner -> one-level-lower Stage 1 research model and whether it is `auto_lower_tier` or `configured`), plus the effective Research plan preview on both hosts:

| Role | Purpose | Saved `(agent / model)` | Effective on current host | Reasoning effort | Family |
|---|---|---|---|---|---|
| `default_guest` | Automatic outside-family guest for Ask and default Debate | ... | ... | ... | ... |
| `researcher` | Lead external analyst in Research Stage 1 | ... | ... | ... | ... |
| `critic` | Adversarial red-teamer in Research Stage 2 and Debate critiques | ... | ... | ... | ... |
| `chair` | Synthesizer in Research (`host` recommended) and `/orca-council challenge` | ... | ... | ... | ... |

Flag three checks clearly:

- **Cross-family & host-switch check:** warn if `default_guest`, `researcher`, or `critic` matches the current host's family, or if `critic` matches `researcher`'s family when 3+ families exist, and show how the alternate-host preview swaps seats automatically while keeping each role's effort policy.
- **Chair overlap check:** if `chair` is pinned to an external model and either host preview reports `chair_author_overlap` or `chair_reviewer_overlap`, point it out plainly and recommend switching `chair` to `host` so the synthesizer stays non-authoring in 3+-family runs.
- **Single-family check:** if only one vendor family is available across all signed-in Orca agents, state that roles will run as fresh same-family sessions (no independent-review credit) and ask whether to save `--same-family-ok on`.

### 3. Pick setup mode, exclusions, models, and per-role reasoning budgets

Each role is configured independently. Never force one global effort across all roles.

For every user decision in setup, ALWAYS use structured **multiple-choice selection with one free-text option** (`ask_question`, `AskUserQuestion`, or `AskQuestion`, which adds the free-text `Other` input automatically; or numbered options with `(Recommended)` first plus a final free-text choice when no picker tool exists).

Ask the user how to proceed, putting automatic selection first:

- **(Recommended) Use automatic live cross-family selection** (clears rigid model pins, sets `chair` to `host`, keeps `inherit` effort and automatic one-level-lower research models so every host switch picks optimal outside-family seats with zero `chair_author_overlap`);
- **Customize per-family lower-tier Stage 1 research models** (override the automatic step-down for any family, for example choosing `gemini-4-hydrogen` vs `gemini-helium` for `google`, or `gpt-6.2-sol` for `openai`);
- **Exclude quota-limited models or families** (for example `antigravity/claude-*` when third-party quota is tight or no standalone account is signed in);
- **Configure all 4 roles individually** (pick exact model and effort per role);
- **Customize specific roles only** (multi-select from `default_guest`, `researcher`, `critic`, `chair`);
- **Keep the current lineup as-is**.

When configuring individual roles, collect **two independent choices** per role:

1. **Model:** offer only live validated `agent / model` entries from step 1 (plus `host (current Orca session) -- Recommended` for `chair`), putting the recommended cross-family choice first.
2. **Reasoning budget (effort) for that role:** put `inherit (Recommended): match the current session's reasoning effort (clamped downward to this model's highest supported level at or below the host effort; omitted with a warning if only higher levels exist)` first, followed by every exact level in the chosen model's `efforts` list (`low`, `medium`, `high`, `xhigh`, `max`, etc.). Skip this step only when `chair` is set to `host`, or when the chosen model has an empty `efforts` list.

Batch model questions cleanly, then batch the matching per-role effort questions so every effort option shown is guaranteed valid for the exact model chosen for that role.

### 4. Save and validate each role

Write every confirmed role through `HELPER` (which validates `(agent, model, effort)` against live Orca before saving atomically; omitting `--effort` defaults to `inherit`):

```text
# For "Use automatic live cross-family selection":
python3 HELPER config set --role default_guest --clear
python3 HELPER config set --role researcher --clear
python3 HELPER config set --role critic --clear
python3 HELPER config set --role chair --host

# Or for explicit per-role pins:
python3 HELPER config set --role default_guest --agent <agent> --model <model> --effort <inherit|level>
python3 HELPER config set --role researcher --agent <agent> --model <model> --effort <inherit|level>
python3 HELPER config set --role critic --agent <agent> --model <model> --effort <inherit|level>
python3 HELPER config set --role chair --host
# or: python3 HELPER config set --role chair --agent <agent> --model <model> --effort <inherit|level>
# Override (or clear) the one-level-lower Stage 1 research model for a specific family:
python3 HELPER config set --research-model google --agent antigravity --model gemini-helium --effort inherit
python3 HELPER config set --research-model openai --agent codex --model gpt-6.2-sol --effort inherit
python3 HELPER config set --research-model google --clear
# Exclude quota-limited or unwanted models/families from automatic selection:
python3 HELPER config set --disable-model "antigravity/claude-*"
# Or re-enable later:
python3 HELPER config set --enable-model "antigravity/claude-*"
```

To change only a role's reasoning budget later without changing its model, run:

```text
python3 HELPER config set --role <role> --effort <inherit|level>
```

If `same_family_ok` changed, save `--same-family-ok on|off`. Never pass `--no-validate` during setup. If any call fails validation, show the exact error and ask the user to choose a valid model or effort.

### 5. Confirm saved state with effective-plan preview

Run `config show`, `roles`, and `plan` (for the current host and, when 2+ families exist, one alternate host):

```text
python3 HELPER config show
python3 HELPER roles --host-agent <current_agent> --host-model <current_model> [--host-effort <current_effort>]
python3 HELPER plan --host-agent <current_agent> --host-model <current_model> [--host-effort <current_effort>] --topology hybrid --depth standard
```

Display the saved path (`~/.agents/orca-council.json`), the verified 4-role table (saved vs. effective agent, model, resolved effort/clamping note, and family), the Research Stage 1/2 effective assignment preview (including alternate-host behavior), and any remaining `overlaps` or `warnings`. Remind the user they can run `/orca-council` right away or re-run `/setup-orca-council` anytime to adjust any role's model or effort.
