---
name: setup-orca-council
description: "Configure each Orca Council role's model and reasoning budget (effort) individually (default_guest, reviewer, builder, inspector, tiebreaker) based on the providers and models currently signed in on Orca. Writes ~/.agents/orca-council.json after validating every choice against live Orca models. Use for /setup-orca-council, /orca-council setup, \"setup council models\", \"configure orca council\", or changing council role models or reasoning effort."
---

# Setup Orca Council

Configure `~/.agents/orca-council.json` so [orca-council](../orca-council/SKILL.md) uses your chosen Orca agent, model, and reasoning budget (effort) independently for every council role.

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

### 2. Inspect current configuration and preview defaults

Run both commands:

```text
python3 HELPER config show
python3 HELPER roles --host-agent <current_agent> --host-model <current_model> [--host-effort <current_effort>]
```

Show a single table of all five configurable roles with their current (or auto-resolved default) `(agent, model, effort, family)` and the model's supported efforts:

| Role | Purpose | Current / Default `(agent / model)` | Reasoning effort | Family |
|---|---|---|---|---|
| `default_guest` | Ask, Back and forth, Hand-off | ... | ... | ... |
| `reviewer` | Loop plan review | ... | ... | ... |
| `builder` | Loop implementation (`host` or delegated worker) | ... | ... | ... |
| `inspector` | Cold post-build code inspection | ... | ... | ... |
| `tiebreaker` | Technical tie-break and `/orca-council challenge` | ... | ... | ... |

Flag two checks clearly:

- **Cross-family check:** warn if `reviewer` matches the host's family or if `inspector` matches `builder`'s family. With three available families, recommend a cold third family for `inspector` and `tiebreaker`.
- **Single-family check:** if only one vendor family is available across all signed-in Orca agents, state that roles will run as fresh same-family sessions and ask whether to save `--same-family-ok on`.

### 3. Pick model and reasoning budget per role

Each role is configured independently. Never force one global effort across all roles.

Ask the user (using `ask_question`, `AskUserQuestion`, `AskQuestion`, or numbered options if unavailable) whether to:

- configure all 5 roles one by one (recommended on first setup);
- customize specific roles only (let them multi-select from `default_guest`, `reviewer`, `builder`, `inspector`, `tiebreaker`);
- accept the shown lineup as-is.

For each role being configured, collect **two independent choices**:

1. **Model:** offer only live validated `agent / model` entries from step 1 (plus `host (current Orca session)` for `builder`), putting the recommended cross-family model first.
2. **Reasoning budget (effort) for that role:** put `inherit (Recommended): match the current session's reasoning effort (clamped to this model's highest supported level)` first, followed by every exact level in the chosen model's `efforts` list (`low`, `medium`, `high`, `xhigh`, `max`, etc.). Skip this step only when `builder` is set to `host`, or when the chosen model has an empty `efforts` list.

Batch model questions cleanly, then batch the matching per-role effort questions so every effort option shown is guaranteed valid for the exact model chosen for that role.

### 4. Save and validate each role

Write every confirmed role through `HELPER` (which validates `(agent, model, effort)` against live Orca before saving atomically; omitting `--effort` defaults to `inherit`):

```text
python3 HELPER config set --role default_guest --agent <agent> --model <model> --effort <inherit|level>
python3 HELPER config set --role reviewer --agent <agent> --model <model> --effort <inherit|level>
python3 HELPER config set --role builder --host
# or: python3 HELPER config set --role builder --agent <agent> --model <model> --effort <inherit|level>
python3 HELPER config set --role inspector --agent <agent> --model <model> --effort <inherit|level>
python3 HELPER config set --role tiebreaker --agent <agent> --model <model> --effort <inherit|level>
```

To change only a role's reasoning budget later without changing its model, run:

```text
python3 HELPER config set --role <role> --effort <inherit|level>
```

If `same_family_ok` changed, save `--same-family-ok on|off`. Never pass `--no-validate` during setup. If any call fails validation, show the exact error and ask the user to choose a valid model or effort.

### 5. Confirm saved state

Run `python3 HELPER config show` and display the saved path (`~/.agents/orca-council.json`) alongside the verified 5-role table showing each role's agent, model, reasoning effort, and family. Remind the user they can invoke `/orca-council` right away or re-run `/setup-orca-council` anytime to adjust any role's model or effort.
