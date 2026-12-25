---
name: setup-orca-council
description: "Configure which Orca agent, model, and reasoning effort each Orca Council role uses (default_guest, reviewer, builder, inspector, tiebreaker) based on the providers and models currently signed in on Orca. Writes ~/.agents/orca-council.json after validating every choice against live Orca models. Use for /setup-orca-council, /orca-council setup, \"setup council models\", \"configure orca council\", or changing council role assignments."
---

# Setup Orca Council

Configure `~/.agents/orca-council.json` so [orca-council](../orca-council/SKILL.md) uses your preferred Orca agents, models, and reasoning efforts for each council role.

Resolve `HELPER` as the absolute path to `../orca-council/scripts/council.py` relative to this file.

## Steps

### 1. Discover live Orca agents and models

Run live discovery against Orca:

```text
python3 HELPER discover
```

If Orca reports `runtime_access_denied`, re-run the command with escalated permissions outside the sandbox. Never guess or hardcode model IDs that `discover` did not return.

Summarize clearly:

- signed-in agents, their available models, inferred vendor families (`openai`, `anthropic`, `google`, `deepseek`, `xai`, etc.), and supported efforts;
- signed-out or unavailable agents (for example, `claude: The provider account is signed out`), noting that one Orca agent such as `antigravity` may still expose models from multiple families (such as `gemini-*` and `claude-*`).

If no agents have available models, tell the user which Orca agent account to sign in to and stop.

### 2. Inspect current configuration

```text
python3 HELPER config show
```

Note the current `budget` (`large`, `medium`, or `small`), any saved role assignments, and any `validation` errors where a previously saved agent or model is now unavailable.

### 3. Pick a reasoning budget

Ask the user for their default reasoning budget using your structured question tool (`ask_question`, `AskUserQuestion`, `AskQuestion`, or numbered options if unavailable). Name the current budget if a config exists:

- `large (xhigh / high reasoning)`: maximum rigor for reviews, inspections, and tie-breaks.
- `medium (high / medium reasoning)`: balanced speed and rigor.
- `small (medium / low reasoning)`: fast, lower-cost council rounds.

Budget effort targets clamp automatically to the highest effort each chosen model actually supports.

### 4. Propose and confirm per-role models

Preview the cross-family lineup for the current session:

```text
python3 HELPER roles --host-agent <current_agent> --host-model <current_model> --budget <chosen_budget>
```

Show a concise table covering all five configurable roles:

| Role | Purpose | Proposed `(agent / model / effort)` | Family |
|---|---|---|---|
| `default_guest` | Ask, Back and forth, Hand-off | ... | ... |
| `reviewer` | Loop plan review | ... | ... |
| `builder` | Loop implementation (`host` or delegated worker) | ... | ... |
| `inspector` | Cold post-build code inspection | ... | ... |
| `tiebreaker` | Technical tie-break and `/orca-council challenge` | ... | ... |

Flag two checks clearly:

- **Cross-family check:** warn if `reviewer` matches the host's family or if `inspector` matches `builder`'s family. With three available families, recommend a cold third family for `inspector` and `tiebreaker`.
- **Single-family check:** if only one vendor family is available across all signed-in Orca agents, state that roles will run as fresh same-family sessions and ask whether to save `--same-family-ok on`.

Ask via structured question whether to accept the proposed lineup or customize specific roles. When customizing a role, present only validated `(agent, model, effort)` choices from step 1 (plus `host` for `builder`).

### 5. Save and validate

Write the chosen budget and every confirmed role through `HELPER` (which validates every agent, model, and effort against live Orca before saving atomically):

```text
python3 HELPER config set --budget <large|medium|small> [--same-family-ok on|off]
python3 HELPER config set --role default_guest --agent <agent> --model <model> --effort <effort>
python3 HELPER config set --role reviewer --agent <agent> --model <model> --effort <effort>
python3 HELPER config set --role builder --host
# or: python3 HELPER config set --role builder --agent <agent> --model <model> --effort <effort>
python3 HELPER config set --role inspector --agent <agent> --model <model> --effort <effort>
python3 HELPER config set --role tiebreaker --agent <agent> --model <model> --effort <effort>
```

Never pass `--no-validate` during setup. If any call fails validation, report the exact error and ask the user to pick an available model or effort.

### 6. Confirm saved state

Run `python3 HELPER config show` and present the saved path (`~/.agents/orca-council.json`) and final verified role table. Remind the user they can invoke `/orca-council` right away or re-run `/setup-orca-council` whenever they sign in to a new Orca provider.
