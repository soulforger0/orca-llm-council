#!/usr/bin/env python3
"""Orca Council helper CLI (Python 3.10+, standard library only).

Discovers live Orca agents and models, manages independent per-role model and
reasoning-effort configuration (default_guest, researcher, critic, chair) with
`inherit` as the default effort, auto-resolves cross-family seats and dynamic
research panels, validates structured critiques, and checks optional Git
read-only snapshots.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid
from typing import Any


CONFIG_VERSION = 3
INHERIT_EFFORT = "inherit"
ROLES = ("default_guest", "researcher", "critic", "chair")
ROLE_DEFAULT_EFFORT = {role: INHERIT_EFFORT for role in ROLES}
EFFORT_ALIASES = {"extra": "xhigh", "extra-high": "xhigh", "extra_high": "xhigh"}
EFFORT_ORDER = ("none", "off", "minimal", "low", "medium", "high", "xhigh", "max", "ultra", "persistent")
FAMILY_PREFERENCE = ("openai", "anthropic", "google", "deepseek", "xai", "other")
SEVERITIES = ("high", "medium", "low")
VERDICTS = ("APPROVED", "REVISE", "BLOCKED")


class CouncilError(Exception):
    pass


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def council_home() -> Path:
    override = os.environ.get("ORCA_COUNCIL_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".agents"


def config_path() -> Path:
    return council_home() / "orca-council.json"


def runs_dir() -> Path:
    return council_home() / "orca-council" / "runs"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def resolve_orca_cli(explicit: str | None = None) -> str:
    """Resolve the Orca CLI executable following Orca's own discovery order."""
    if explicit:
        return explicit
    env_cmd = os.environ.get("ORCA_CLI_COMMAND")
    if env_cmd:
        return env_cmd
    if os.environ.get("ORCA_DEV_REPO_ROOT"):
        found = shutil.which("orca-dev")
        if found:
            return found
    if sys.platform.startswith("linux"):
        found = shutil.which("orca-ide")
        if found:
            return found
    found = shutil.which("orca")
    if found:
        return found
    mac_bundled = Path("/Applications/Orca.app/Contents/Resources/bin/orca")
    if mac_bundled.is_file():
        return str(mac_bundled)
    raise CouncilError(
        "Orca CLI not found. Set ORCA_CLI_COMMAND, add `orca` to PATH, or pass --orca-cli."
    )


def run_orca_json(orca_cli: str, args: list[str], timeout: int = 30) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            [orca_cli, *args, "--json"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise CouncilError(f"Orca CLI executable not found: {orca_cli}") from exc
    except subprocess.TimeoutExpired as exc:
        raise CouncilError(f"Orca command timed out after {timeout}s: {' '.join(args)}") from exc

    raw = proc.stdout.strip()
    if not raw:
        err = proc.stderr.strip() or f"exit code {proc.returncode}"
        raise CouncilError(f"Orca command returned no JSON ({' '.join(args)}): {err}")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise CouncilError(f"Invalid JSON from Orca ({' '.join(args)}): {raw[:200]}") from exc
    if not isinstance(data, dict):
        raise CouncilError(f"Unexpected Orca JSON shape for {' '.join(args)}.")
    if not data.get("ok"):
        err_obj = data.get("error") or {}
        code = err_obj.get("code", "unknown_error")
        msg = err_obj.get("message", "Orca command failed.")
        raise CouncilError(f"Orca error [{code}]: {msg}")
    return data


def infer_family(model_id: str | None, agent_id: str | None = None) -> str:
    """Infer model vendor family from model ID first, falling back to agent ID."""
    mid = (model_id or "").lower().strip()
    prefix = ""
    if "/" in mid:
        prefix, mid_tail = mid.split("/", 1)
    else:
        mid_tail = mid

    for token in (mid_tail, prefix):
        if any(k in token for k in ("claude", "anthropic", "opus", "sonnet", "haiku", "fable")):
            return "anthropic"
        if (
            re.search(r"(^|[-_/])(gpt|o1|o3|o4|codex|astra|sol|luna)($|[-_./0-9])", token)
            or "openai" in token
        ):
            return "openai"
        if any(k in token for k in ("gemini", "google", "neon", "carbon", "helium", "hydrogen")):
            return "google"
        if "deepseek" in token:
            return "deepseek"
        if "grok" in token or "xai" in token:
            return "xai"
        if any(k in token for k in ("qwen", "kimi", "moonshot", "minimax", "glm", "doubao", "llama", "mistral")):
            return token.split("-")[0].split("/")[0]

    aid = (agent_id or "").lower().strip()
    if aid == "claude":
        return "anthropic"
    if aid == "codex":
        return "openai"
    if aid == "antigravity":
        return "google"
    if aid == "dsh":
        return "deepseek"
    if aid == "grok":
        return "xai"
    return "other"


def normalize_catalog(installed_resp: dict[str, Any], models_resp: dict[str, Any]) -> dict[str, Any]:
    """Combine `orca agent installed` and `orca agent models` into a normalized catalog."""
    installed_list = (installed_resp.get("result") or {}).get("agents") or []
    installed_map = {a["id"]: a for a in installed_list if isinstance(a, dict) and a.get("id")}

    models_result = models_resp.get("result")
    entries = models_result if isinstance(models_result, list) else []

    agents_out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("agent"):
            continue
        aid = str(entry["agent"])
        seen_ids.add(aid)
        meta = installed_map.get(aid, {})
        error = entry.get("error")
        raw_models = entry.get("models") if isinstance(entry.get("models"), list) else []
        norm_models = []
        for m in raw_models:
            if not isinstance(m, dict) or not m.get("id"):
                continue
            mid = str(m["id"])
            efforts = [
                str(e["value"])
                for e in (m.get("efforts") or [])
                if isinstance(e, dict) and e.get("value")
            ]
            norm_models.append({
                "id": mid,
                "label": str(m.get("label") or mid),
                "family": infer_family(mid, aid),
                "is_default": bool(m.get("isDefault")),
                "efforts": efforts,
                "default_effort": m.get("defaultEffort") or m.get("declaredDefaultEffort"),
            })
        agents_out.append({
            "id": aid,
            "name": str(meta.get("name") or aid),
            "is_default_agent": bool(meta.get("default")),
            "available": (not error) and bool(norm_models),
            "error": error,
            "models": norm_models,
        })

    for aid, meta in installed_map.items():
        if aid in seen_ids:
            continue
        agents_out.append({
            "id": aid,
            "name": str(meta.get("name") or aid),
            "is_default_agent": bool(meta.get("default")),
            "available": True,
            "error": None,
            "models": [],
        })

    families: dict[str, list[dict[str, Any]]] = {}
    for ag in agents_out:
        if not ag["available"]:
            continue
        for m in ag["models"]:
            families.setdefault(m["family"], []).append({
                "agent": ag["id"],
                "model": m["id"],
                "label": m["label"],
                "efforts": m["efforts"],
                "default_effort": m["default_effort"],
                "is_default": m["is_default"],
            })

    return {
        "discovered_at": now_iso(),
        "agents": agents_out,
        "available_families": sorted(families.keys()),
        "models_by_family": families,
    }


def discover_live(orca_cli: str | None = None, worktree: str | None = None) -> dict[str, Any]:
    cli = resolve_orca_cli(orca_cli)
    inst_args = ["agent", "installed"]
    mod_args = ["agent", "models"]
    if worktree:
        inst_args.extend(["--worktree", worktree])
        mod_args.extend(["--worktree", worktree])
    installed = run_orca_json(cli, inst_args)
    models = run_orca_json(cli, mod_args)
    catalog = normalize_catalog(installed, models)
    catalog["orca_cli"] = cli
    return catalog


def load_config(*, strict: bool = False) -> dict[str, Any]:
    path = config_path()
    empty = {"version": CONFIG_VERSION, "same_family_ok": False, "roles": {}}
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return empty
    except OSError as exc:
        if strict:
            raise CouncilError(f"Cannot read {path}: {exc}") from exc
        return empty
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("Config root must be a JSON object.")
    except ValueError as exc:
        if strict:
            raise CouncilError(f"Malformed config at {path}: {exc}") from exc
        return empty

    raw_roles = data.get("roles") if isinstance(data.get("roles"), dict) else {}
    migrated: dict[str, Any] = {}
    for role in ROLES:
        if role in raw_roles and isinstance(raw_roles[role], dict):
            migrated[role] = raw_roles[role]
    # Migrate v1/v2 coding-era role names cleanly while preserving cross-family pairing
    if "researcher" not in migrated and isinstance(raw_roles.get("reviewer"), dict):
        migrated["researcher"] = raw_roles["reviewer"]
    if "critic" not in migrated:
        if isinstance(raw_roles.get("inspector"), dict):
            migrated["critic"] = raw_roles["inspector"]
        elif isinstance(raw_roles.get("reviewer"), dict):
            migrated["critic"] = raw_roles["reviewer"]
    if "chair" not in migrated and isinstance(raw_roles.get("tiebreaker"), dict):
        migrated["chair"] = raw_roles["tiebreaker"]

    return {
        "version": CONFIG_VERSION,
        "same_family_ok": bool(data.get("same_family_ok", False)),
        "roles": migrated,
        **({"updated_at": data["updated_at"]} if data.get("updated_at") else {}),
    }


def find_model_in_catalog(
    catalog: dict[str, Any],
    agent_id: str,
    model_id: str | None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    for ag in catalog.get("agents", []):
        if ag["id"] != agent_id:
            continue
        if model_id is None:
            default_m = next((m for m in ag["models"] if m.get("is_default")), None)
            if not default_m and ag["models"]:
                default_m = ag["models"][0]
            return ag, default_m
        for m in ag["models"]:
            if m["id"] == model_id:
                return ag, m
        return ag, None
    return None, None


def normalize_effort(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    return EFFORT_ALIASES.get(cleaned, cleaned)


def pick_effort(supported_efforts: list[str], target: str | None, fallback: str | None = None) -> str | None:
    """Pick `target` when supported, else the closest effort on EFFORT_ORDER, else fallback."""
    if not supported_efforts:
        return None
    norm = normalize_effort(target)
    if norm and norm in supported_efforts:
        return norm
    if norm and norm in EFFORT_ORDER:
        idx = EFFORT_ORDER.index(norm)
        for cand in reversed(EFFORT_ORDER[: idx + 1]):
            if cand in supported_efforts:
                return cand
        for cand in EFFORT_ORDER[idx + 1 :]:
            if cand in supported_efforts:
                return cand
    if fallback and fallback in supported_efforts:
        return fallback
    return supported_efforts[0]


def validate_seat(catalog: dict[str, Any], seat: dict[str, Any]) -> tuple[bool, str | None]:
    """Validate that a seat (agent, model, effort) is currently available in Orca."""
    if seat.get("mode") == "host":
        return True, None
    aid = seat.get("agent")
    mid = seat.get("model")
    eff = normalize_effort(seat.get("effort"))
    if not aid:
        return False, "Missing agent id."
    ag, mod = find_model_in_catalog(catalog, aid, mid)
    if ag is None:
        return False, f"Agent '{aid}' is not installed in Orca."
    if not ag["available"]:
        return False, f"Agent '{aid}' is unavailable: {ag.get('error') or 'no models available'}."
    if mid:
        if mod is None:
            avail = ", ".join(m["id"] for m in ag["models"]) or "none"
            return False, f"Model '{mid}' is not available on agent '{aid}' (available: {avail})."
        if eff and eff != INHERIT_EFFORT:
            if not mod["efforts"]:
                return False, f"Model '{aid}/{mid}' does not accept a reasoning effort setting."
            if eff not in mod["efforts"]:
                return False, (
                    f"Effort '{eff}' is not supported by '{aid}/{mid}' "
                    f"(supported: {', '.join(mod['efforts'])} or {INHERIT_EFFORT})."
                )
    elif eff and eff != INHERIT_EFFORT:
        return False, "Cannot set --effort without --model (Orca requires --model when passing --effort)."
    return True, None


def choose_best_model_for_family(
    catalog: dict[str, Any],
    family: str,
    role: str,
    preferred_agent: str | None = None,
) -> dict[str, Any] | None:
    """Pick the default model in `family` for an unconfigured `role`."""
    candidates = catalog.get("models_by_family", {}).get(family) or []
    if not candidates:
        return None

    def score(c: dict[str, Any]) -> tuple[int, int, int, int]:
        mid = c["model"].lower()
        pref_ag = 1 if (preferred_agent and c["agent"] == preferred_agent) else 0
        is_def = 1 if c.get("is_default") else 0
        is_orch = -1 if "orchestrator" in mid else 0
        flagship = 1 if any(k in mid for k in ("astra", "opus", "neon", "fable", "pro")) else 0
        return (pref_ag, is_orch, is_def, flagship)

    best = sorted(candidates, key=score, reverse=True)[0]
    return {
        "agent": best["agent"],
        "model": best["model"],
        "effort": ROLE_DEFAULT_EFFORT.get(role, INHERIT_EFFORT),
        "family": family,
    }


def format_worker_flags(seat: dict[str, Any]) -> list[str]:
    if seat.get("mode") == "host":
        return []
    flags = ["--agent", seat["agent"]]
    if seat.get("model"):
        flags.extend(["--model", seat["model"]])
        eff = seat.get("effort")
        if eff and eff != INHERIT_EFFORT:
            flags.extend(["--effort", eff])
    return flags


def resolve_seat_effort(
    catalog: dict[str, Any],
    seat: dict[str, Any],
    host_effort: str | None,
) -> dict[str, Any]:
    """Resolve `inherit` against `host_effort` (clamping to the model's supported levels)."""
    out = dict(seat)
    norm_host = normalize_effort(host_effort)
    if out.get("mode") == "host":
        out["effort"] = norm_host
        out["configured_effort"] = INHERIT_EFFORT
        out["effort_source"] = "host session"
        out["worker_flags"] = []
        return out

    _, mod = find_model_in_catalog(catalog, out["agent"], out.get("model"))
    supported = list(mod["efforts"]) if mod else []
    configured = normalize_effort(out.get("effort")) or INHERIT_EFFORT
    out["configured_effort"] = configured
    if mod:
        out["supported_efforts"] = supported

    if configured == INHERIT_EFFORT:
        if not supported:
            out["effort"] = None
            out["effort_source"] = "inherit (model has no effort setting)"
        elif norm_host:
            resolved = pick_effort(supported, norm_host, mod.get("default_effort") if mod else None)
            out["effort"] = resolved
            if resolved == norm_host:
                out["effort_source"] = f"inherited ({norm_host})"
            else:
                out["effort_source"] = f"inherited (clamped from {norm_host} to {resolved})"
        else:
            out["effort"] = None
            out["effort_source"] = "inherit (host effort not passed; using provider default)"
    else:
        out["effort"] = configured
        out["effort_source"] = "explicit"

    out["worker_flags"] = format_worker_flags(out)
    return out


def apply_effort_override(
    catalog: dict[str, Any],
    seat: dict[str, Any],
    effort: str | None,
) -> dict[str, Any]:
    norm = normalize_effort(effort)
    if not norm:
        return seat
    if seat.get("mode") == "host":
        raise CouncilError("Cannot apply an explicit reasoning effort to a role assigned to 'host'.")
    updated = dict(seat)
    updated["effort"] = norm
    ok, err = validate_seat(catalog, updated)
    if not ok:
        raise CouncilError(err or f"Effort '{norm}' is not valid for {seat.get('agent')}/{seat.get('model')}.")
    return updated


def parse_seat_override(
    raw: str,
    catalog: dict[str, Any],
    role: str,
    effort_override: str | None = None,
) -> dict[str, Any]:
    """Parse overrides like 'codex', 'codex:gpt-6.3-astra', 'antigravity/claude-opus-5-5:inherit', or 'host'."""
    val = raw.strip()
    norm_override = normalize_effort(effort_override)
    if val.lower() == "host":
        if norm_override:
            raise CouncilError("Cannot combine 'host' with an explicit reasoning effort override.")
        return {"mode": "host"}

    default_target = ROLE_DEFAULT_EFFORT.get(role, INHERIT_EFFORT)

    for ag in catalog.get("agents", []):
        if ag["id"] == val:
            if not ag["available"]:
                raise CouncilError(f"Agent '{val}' is unavailable: {ag.get('error') or 'signed out'}")
            mod = next((m for m in ag["models"] if m["is_default"]), None) or (ag["models"][0] if ag["models"] else None)
            if not mod:
                if norm_override and norm_override != INHERIT_EFFORT:
                    raise CouncilError(f"Agent '{val}' has no listed models to pair with effort '{norm_override}'.")
                return {"agent": ag["id"], "model": None, "effort": default_target, "family": infer_family(None, ag["id"])}
            eff = norm_override or default_target
            seat = {"agent": ag["id"], "model": mod["id"], "effort": eff, "family": mod["family"]}
            ok, err = validate_seat(catalog, seat)
            if not ok:
                raise CouncilError(err or f"Invalid seat '{raw}'.")
            return seat

    parts = re.split(r"[:/]", val)
    if len(parts) >= 2:
        aid = parts[0]
        mid = parts[1]
        inline_eff = normalize_effort(parts[2]) if len(parts) >= 3 else None
        eff = norm_override or inline_eff or default_target
        seat = {"agent": aid, "model": mid, "effort": eff, "family": infer_family(mid, aid)}
        ok, err = validate_seat(catalog, seat)
        if not ok:
            raise CouncilError(err or f"Invalid seat '{raw}'.")
        return seat

    for ag in catalog.get("agents", []):
        if not ag["available"]:
            continue
        for m in ag["models"]:
            if m["id"] == val:
                eff = norm_override or default_target
                seat = {"agent": ag["id"], "model": m["id"], "effort": eff, "family": m["family"]}
                ok, err = validate_seat(catalog, seat)
                if not ok:
                    raise CouncilError(err or f"Invalid seat '{raw}'.")
                return seat

    fam_alias = {"claude": "anthropic", "gemini": "google", "gpt": "openai", "codex": "openai"}
    fam = fam_alias.get(val.lower(), val.lower())
    chosen = choose_best_model_for_family(catalog, fam, role)
    if chosen:
        return apply_effort_override(catalog, chosen, norm_override)

    raise CouncilError(f"Could not resolve '{raw}' to an available Orca agent, model, or family.")


def resolve_roles(
    catalog: dict[str, Any],
    config: dict[str, Any],
    *,
    host_agent: str,
    host_model: str | None = None,
    host_effort: str | None = None,
    default_guest: str | None = None,
    default_guest_effort: str | None = None,
    researcher: str | None = None,
    researcher_effort: str | None = None,
    critic: str | None = None,
    critic_effort: str | None = None,
    chair: str | None = None,
    chair_effort: str | None = None,
) -> dict[str, Any]:
    same_family_ok = bool(config.get("same_family_ok"))
    host_family = infer_family(host_model, host_agent)
    host_seat = {
        "agent": host_agent,
        "model": host_model,
        "effort": normalize_effort(host_effort),
        "family": host_family,
        "mode": "host",
    }

    avail_families = [
        f for f in FAMILY_PREFERENCE if f in catalog.get("available_families", [])
    ] + [
        f for f in catalog.get("available_families", []) if f not in FAMILY_PREFERENCE
    ]
    if not avail_families:
        raise CouncilError("No signed-in Orca agents with available models were found.")

    saved_roles = config.get("roles") or {}
    warnings: list[str] = []

    def from_saved(role_name: str) -> dict[str, Any] | None:
        raw = saved_roles.get(role_name)
        if not isinstance(raw, dict):
            return None
        if raw.get("mode") == "host":
            return dict(host_seat)
        ok, err = validate_seat(catalog, raw)
        if not ok:
            warnings.append(f"Saved role '{role_name}' is currently unavailable ({err}).")
            return None
        return {
            "agent": raw["agent"],
            "model": raw.get("model"),
            "effort": normalize_effort(raw.get("effort")) or INHERIT_EFFORT,
            "family": infer_family(raw.get("model"), raw.get("agent")),
        }

    saved_valid: dict[str, dict[str, Any]] = {}
    for rn in ROLES:
        s = from_saved(rn)
        if s is not None:
            saved_valid[rn] = s

    def pick_outside(
        exclude_families: set[str],
        role_name: str,
        allow_fallback: bool,
        prefer_saved_order: tuple[str, ...] = (),
    ) -> dict[str, Any] | None:
        for pref_role in prefer_saved_order:
            cand = saved_valid.get(pref_role)
            if cand and cand.get("mode") != "host" and cand["family"] not in exclude_families:
                return dict(cand)
        for fam in avail_families:
            if fam not in exclude_families:
                cand = choose_best_model_for_family(catalog, fam, role_name)
                if cand:
                    return cand
        if allow_fallback:
            for fam in avail_families:
                cand = choose_best_model_for_family(catalog, fam, role_name)
                if cand:
                    return cand
        return None

    # 1. Default guest: ALWAYS auto-selects outside the host model family when another family exists
    if default_guest:
        default_guest_seat = parse_seat_override(default_guest, catalog, "default_guest", default_guest_effort)
    else:
        saved_dg = saved_valid.get("default_guest")
        if saved_dg and saved_dg.get("mode") != "host" and (
            saved_dg["family"] != host_family or len(avail_families) == 1 or same_family_ok
        ):
            default_guest_seat = dict(saved_dg)
        else:
            if saved_dg and saved_dg.get("mode") != "host" and saved_dg["family"] == host_family and len(avail_families) > 1:
                warnings.append(
                    f"Saved default_guest ({saved_dg['agent']}/{saved_dg['model']}) matches host family '{host_family}'; "
                    "auto-selected an outside-family guest."
                )
            default_guest_seat = pick_outside(
                {host_family},
                "default_guest",
                allow_fallback=True,
                prefer_saved_order=("researcher", "critic", "chair"),
            )
        if default_guest_seat and default_guest_effort:
            default_guest_seat = apply_effort_override(catalog, default_guest_seat, default_guest_effort)

    if default_guest_seat is None:
        raise CouncilError("No available seat found for default_guest.")

    # 2. Researcher: lead external research analyst (prefers outside host family)
    if researcher:
        researcher_seat = parse_seat_override(researcher, catalog, "researcher", researcher_effort)
    else:
        saved_res = saved_valid.get("researcher")
        if saved_res and saved_res.get("mode") != "host" and (
            saved_res["family"] != host_family or len(avail_families) == 1 or same_family_ok
        ):
            researcher_seat = dict(saved_res)
        else:
            if saved_res and saved_res.get("mode") != "host" and saved_res["family"] == host_family and len(avail_families) > 1:
                warnings.append(
                    f"Saved researcher ({saved_res['agent']}/{saved_res['model']}) matches host family '{host_family}'; "
                    "auto-selected an outside-family researcher."
                )
            researcher_seat = pick_outside(
                {host_family},
                "researcher",
                allow_fallback=True,
                prefer_saved_order=("default_guest", "critic", "chair"),
            )
        if researcher_seat and researcher_effort:
            researcher_seat = apply_effort_override(catalog, researcher_seat, researcher_effort)

    if researcher_seat is None:
        raise CouncilError("No available seat found for researcher.")

    # 3. Critic: prefers a distinct family from both host and researcher when 3+ families exist
    if critic:
        critic_seat = parse_seat_override(critic, catalog, "critic", critic_effort)
    else:
        saved_crit = saved_valid.get("critic")
        if saved_crit and saved_crit.get("mode") != "host" and (
            saved_crit["family"] != host_family or len(avail_families) == 1 or same_family_ok
        ):
            critic_seat = dict(saved_crit)
        else:
            if saved_crit and saved_crit.get("mode") != "host" and saved_crit["family"] == host_family and len(avail_families) > 1:
                warnings.append(
                    f"Saved critic ({saved_crit['agent']}/{saved_crit['model']}) matches host family '{host_family}'; "
                    "auto-selected an outside-family critic."
                )
            critic_seat = (
                pick_outside(
                    {host_family, researcher_seat["family"]},
                    "critic",
                    allow_fallback=False,
                    prefer_saved_order=("chair", "default_guest"),
                )
                or pick_outside(
                    {host_family},
                    "critic",
                    allow_fallback=True,
                    prefer_saved_order=("default_guest", "researcher"),
                )
            )
        if critic_seat and critic_effort:
            critic_seat = apply_effort_override(catalog, critic_seat, critic_effort)

    if critic_seat is None:
        raise CouncilError("No available seat found for critic.")

    # 4. Chair: synthesizer (defaults to host unless explicitly configured/overridden)
    if chair:
        chair_seat = parse_seat_override(chair, catalog, "chair", chair_effort)
        if chair_seat.get("mode") == "host":
            chair_seat = dict(host_seat)
    else:
        saved_chair = saved_valid.get("chair")
        chair_seat = dict(saved_chair) if saved_chair else dict(host_seat)
        if chair_effort:
            chair_seat = apply_effort_override(catalog, chair_seat, chair_effort)

    # 5. Challenge / Tiebreaker seat: always an external read-only worker preferring an unused family
    if chair_seat.get("mode") != "host" and chair_seat["family"] not in {host_family, default_guest_seat["family"]}:
        challenge_seat = dict(chair_seat)
    else:
        challenge_seat = (
            pick_outside(
                {host_family, default_guest_seat["family"]},
                "chair",
                allow_fallback=False,
                prefer_saved_order=("critic", "researcher"),
            )
            or pick_outside(
                {host_family, researcher_seat["family"]},
                "chair",
                allow_fallback=False,
                prefer_saved_order=("critic", "default_guest"),
            )
            or pick_outside({host_family}, "chair", allow_fallback=True)
        )

    # 6. Dynamic Research panel: deduplicated cross-family list of external seats + any extra available families
    panel: list[dict[str, Any]] = []
    seen_families: set[str] = {host_family}
    for label, candidate in (
        ("researcher", researcher_seat),
        ("critic", critic_seat),
        ("chair", chair_seat),
        ("default_guest", default_guest_seat),
    ):
        if candidate and candidate.get("mode") != "host" and candidate["family"] not in seen_families:
            entry = dict(candidate)
            entry["suggested_role"] = label
            panel.append(entry)
            seen_families.add(candidate["family"])

    for fam in avail_families:
        if fam not in seen_families:
            extra = choose_best_model_for_family(catalog, fam, "researcher")
            if extra:
                extra["suggested_role"] = "researcher"
                panel.append(extra)
                seen_families.add(fam)

    if not panel:
        entry = dict(researcher_seat)
        entry["suggested_role"] = "researcher"
        panel.append(entry)

    same_family_roles: list[str] = []
    if default_guest_seat["family"] == host_family:
        same_family_roles.append("default_guest")
    if researcher_seat["family"] == host_family:
        same_family_roles.append("researcher")
    if critic_seat["family"] == host_family:
        same_family_roles.append("critic")

    def decorate(seat: dict[str, Any] | None) -> dict[str, Any] | None:
        if seat is None:
            return None
        return resolve_seat_effort(catalog, seat, host_effort)

    return {
        "available_families": avail_families,
        "host_effort": normalize_effort(host_effort),
        "host": decorate(host_seat),
        "default_guest": decorate(default_guest_seat),
        "researcher": decorate(researcher_seat),
        "critic": decorate(critic_seat),
        "chair": decorate(chair_seat),
        "challenge": decorate(challenge_seat),
        "panel": [decorate(p) for p in panel],
        "same_family": same_family_roles,
        "warnings": warnings,
    }


def extract_json_payload(text: str) -> dict[str, Any]:
    """Parse raw JSON or a ```json fenced block from a critique/review output file."""
    stripped = text.strip()
    if stripped.startswith("{"):
        return json.loads(stripped)
    matches = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, flags=re.DOTALL)
    for candidate in reversed(matches):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            continue
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end > start:
        return json.loads(stripped[start : end + 1])
    raise CouncilError("No JSON object found in review output.")


def validate_review_obj(obj: Any) -> dict[str, Any]:
    """Enforce structured critique/review JSON schema."""
    if not isinstance(obj, dict):
        raise CouncilError("Review payload must be a JSON object.")
    required = ("verdict", "summary", "findings", "coverage", "limitations")
    missing = [k for k in required if k not in obj]
    if missing:
        raise CouncilError(f"Review missing required keys: {', '.join(missing)}")
    verdict = obj["verdict"]
    if verdict not in VERDICTS:
        raise CouncilError(f"Invalid verdict '{verdict}'; expected one of {', '.join(VERDICTS)}.")
    summary = obj["summary"]
    if not isinstance(summary, str) or not summary.strip():
        raise CouncilError("Review summary must be a non-empty string.")
    findings = obj["findings"]
    if not isinstance(findings, list):
        raise CouncilError("Review findings must be a list.")
    seen_ids: set[str] = set()
    material_findings: list[str] = []
    for idx, f in enumerate(findings):
        if not isinstance(f, dict):
            raise CouncilError(f"Finding #{idx} must be an object.")
        for key in ("id", "severity", "target", "evidence", "suggestion"):
            alias = {"target": "path", "suggestion": "fix"}.get(key)
            val = f.get(key) or (f.get(alias) if alias else None)
            if not isinstance(val, str) or not val.strip():
                raise CouncilError(f"Finding #{idx} missing non-empty string '{key}'.")
        fid = f["id"]
        if fid in seen_ids:
            raise CouncilError(f"Duplicate finding id '{fid}'.")
        seen_ids.add(fid)
        sev = f["severity"]
        if sev not in SEVERITIES:
            raise CouncilError(f"Finding '{fid}' has invalid severity '{sev}' (expected high/medium/low).")
        if sev in ("high", "medium"):
            material_findings.append(fid)

    if verdict == "APPROVED" and material_findings:
        raise CouncilError(
            f"Verdict APPROVED conflicts with material findings: {', '.join(material_findings)}."
        )

    coverage = obj["coverage"]
    if not isinstance(coverage, list) or not coverage or not all(isinstance(c, str) and c.strip() for c in coverage):
        raise CouncilError("Review coverage must be a non-empty list of strings.")

    limitations = obj["limitations"]
    if not isinstance(limitations, list) or not all(isinstance(x, str) for x in limitations):
        raise CouncilError("Review limitations must be a list of strings.")

    return {
        "verdict": verdict,
        "summary": summary.strip(),
        "findings": findings,
        "coverage": coverage,
        "limitations": limitations,
    }


def is_git_repo(path: Path) -> bool:
    proc = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=path,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode == 0 and proc.stdout.strip() == b"true"


def git_bytes(repo: Path, *args: str) -> bytes:
    proc = subprocess.run(["git", *args], cwd=repo, capture_output=True, timeout=30)
    if proc.returncode != 0:
        raise CouncilError(proc.stderr.decode("utf-8", errors="replace").strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def compute_snapshot(repo: Path, base: str = "HEAD") -> dict[str, Any]:
    """Fingerprint tracked, staged, deleted, and untracked Git files, or report non-Git folder cleanly."""
    repo = repo.resolve()
    if not repo.is_dir():
        raise CouncilError(f"Directory not found: {repo}")
    if not is_git_repo(repo):
        return {
            "repo": str(repo),
            "in_git_repo": False,
            "unchanged": True,
        }

    head_check = subprocess.run(["git", "rev-parse", "--verify", f"{base}^{{commit}}"], cwd=repo, capture_output=True, timeout=10)
    if head_check.returncode != 0:
        return {
            "repo": str(repo),
            "in_git_repo": True,
            "has_commits": False,
            "unchanged": True,
        }

    base_commit = head_check.stdout.decode("utf-8").strip()
    name_status_raw = git_bytes(repo, "diff", "--no-renames", "--name-status", "-z", base_commit)
    tokens = [t.decode("utf-8", errors="surrogateescape") for t in name_status_raw.split(b"\0") if t]
    tracked: list[dict[str, str]] = []
    i = 0
    while i + 1 < len(tokens):
        status = tokens[i]
        rel = tokens[i + 1]
        i += 2
        full = repo / rel
        if status.startswith("D") or not full.exists():
            file_hash = "DELETED"
        elif full.is_symlink():
            file_hash = "SYMLINK:" + sha256_bytes(os.readlink(full).encode("utf-8"))
        elif full.is_file():
            file_hash = sha256_bytes(full.read_bytes())
        else:
            file_hash = "NONFILE"
        tracked.append({"status": status, "path": rel, "sha256": file_hash})

    untracked_raw = git_bytes(repo, "ls-files", "--others", "--exclude-standard", "-z")
    untracked_paths = sorted(
        t.decode("utf-8", errors="surrogateescape") for t in untracked_raw.split(b"\0") if t
    )
    untracked: list[dict[str, str]] = []
    for rel in untracked_paths:
        full = repo / rel
        if full.is_symlink():
            file_hash = "SYMLINK:" + sha256_bytes(os.readlink(full).encode("utf-8"))
        elif full.is_file():
            file_hash = sha256_bytes(full.read_bytes())
        else:
            file_hash = "NONFILE"
        untracked.append({"status": "??", "path": rel, "sha256": file_hash})

    tracked.sort(key=lambda x: x["path"])
    manifest_blob = json.dumps({"base": base_commit, "tracked": tracked, "untracked": untracked}, sort_keys=True).encode("utf-8")
    return {
        "repo": str(repo),
        "in_git_repo": True,
        "has_commits": True,
        "base": base_commit,
        "tracked": tracked,
        "untracked": untracked,
        "clean": not tracked and not untracked,
        "fingerprint": sha256_bytes(manifest_blob),
    }


def apply_config_set(
    cfg: dict[str, Any],
    catalog: dict[str, Any] | None,
    *,
    role: str | None = None,
    agent: str | None = None,
    model: str | None = None,
    effort: str | None = None,
    as_host: bool = False,
    clear: bool = False,
    same_family_ok: str | None = None,
) -> dict[str, Any]:
    """Mutate a copy of `cfg` with per-role model and/or reasoning-effort settings."""
    out = json.loads(json.dumps(cfg))
    out["version"] = CONFIG_VERSION
    out.setdefault("roles", {})
    norm_effort = normalize_effort(effort)

    if same_family_ok is not None:
        out["same_family_ok"] = same_family_ok == "on"

    if role:
        if role not in ROLES:
            raise CouncilError(f"Unknown role '{role}'. Valid roles: {', '.join(ROLES)}.")
        if clear:
            out["roles"].pop(role, None)
        elif as_host:
            if role != "chair":
                raise CouncilError("Only 'chair' can be set to --host.")
            if norm_effort:
                raise CouncilError("Cannot set --effort together with --host.")
            out["roles"][role] = {"mode": "host"}
        else:
            existing = out["roles"].get(role)
            if not agent and not model and norm_effort:
                if not isinstance(existing, dict) or existing.get("mode") == "host" or not existing.get("agent"):
                    raise CouncilError(
                        f"Role '{role}' has no saved model yet. Pass --agent and --model along with --effort."
                    )
                if not existing.get("model") and norm_effort != INHERIT_EFFORT:
                    raise CouncilError(
                        f"Role '{role}' has no saved model id. Pass --model along with --effort."
                    )
                seat = dict(existing)
                seat["effort"] = norm_effort
            else:
                if not agent:
                    raise CouncilError("--agent is required when setting a role (or pass --host / --clear / --effort for an existing role).")
                if norm_effort and norm_effort != INHERIT_EFFORT and not model:
                    raise CouncilError("--effort requires --model.")
                seat = {
                    "agent": agent,
                    "model": model,
                    "effort": norm_effort or INHERIT_EFFORT,
                    "family": infer_family(model, agent),
                }

            if catalog is not None:
                ok, err = validate_seat(catalog, seat)
                if not ok:
                    raise CouncilError(err or "Seat validation failed.")
            out["roles"][role] = seat

    out["updated_at"] = now_iso()
    return out


def cmd_discover(args: argparse.Namespace) -> dict[str, Any]:
    return discover_live(args.orca_cli, args.worktree)


def cmd_config_show(args: argparse.Namespace) -> dict[str, Any]:
    cfg = load_config(strict=False)
    out: dict[str, Any] = {
        "config_path": str(config_path()),
        "exists": config_path().is_file(),
        "config": cfg,
    }
    if not args.offline:
        catalog = discover_live(args.orca_cli, args.worktree)
        checks = {}
        for role, seat in (cfg.get("roles") or {}).items():
            ok, err = validate_seat(catalog, seat)
            supported: list[str] = []
            if seat.get("mode") != "host" and seat.get("agent") and seat.get("model"):
                _, mod = find_model_in_catalog(catalog, seat["agent"], seat["model"])
                if mod:
                    supported = mod["efforts"]
            checks[role] = {"valid": ok, "error": err, "supported_efforts": supported}
        out["validation"] = checks
        out["available_families"] = catalog["available_families"]
    return out


def cmd_config_set(args: argparse.Namespace) -> dict[str, Any]:
    cfg = load_config(strict=True)
    catalog = discover_live(args.orca_cli, args.worktree) if not args.no_validate else None
    updated = apply_config_set(
        cfg,
        catalog,
        role=args.role,
        agent=args.agent,
        model=args.model,
        effort=args.effort,
        as_host=args.host,
        clear=args.clear,
        same_family_ok=args.same_family_ok,
    )
    save_json_atomic(config_path(), updated)
    return {"saved": True, "config_path": str(config_path()), "config": updated}


def cmd_roles(args: argparse.Namespace) -> dict[str, Any]:
    catalog = discover_live(args.orca_cli, args.worktree)
    cfg = load_config(strict=False)
    return resolve_roles(
        catalog,
        cfg,
        host_agent=args.host_agent,
        host_model=args.host_model,
        host_effort=args.host_effort,
        default_guest=args.default_guest,
        default_guest_effort=args.default_guest_effort,
        researcher=args.researcher,
        researcher_effort=args.researcher_effort,
        critic=args.critic,
        critic_effort=args.critic_effort,
        chair=args.chair,
        chair_effort=args.chair_effort,
    )


def cmd_validate_review(args: argparse.Namespace) -> dict[str, Any]:
    raw_text = Path(args.file).read_text(encoding="utf-8") if args.file != "-" else sys.stdin.read()
    parsed = extract_json_payload(raw_text)
    review = validate_review_obj(parsed)
    record: dict[str, Any] = {
        "valid": True,
        "recorded_at": now_iso(),
        "review": review,
    }
    if args.agent:
        record["seat"] = {
            "agent": args.agent,
            "model": args.model,
            "effort": args.effort,
            "family": infer_family(args.model, args.agent),
        }
    if args.out:
        out_path = Path(args.out).resolve()
        save_json_atomic(out_path, record)
        record["saved_to"] = str(out_path)
    return record


def cmd_snapshot(args: argparse.Namespace) -> dict[str, Any]:
    snap = compute_snapshot(Path(args.repo), args.base)
    if args.compare and snap.get("in_git_repo") and snap.get("has_commits", True):
        prev = json.loads(Path(args.compare).read_text(encoding="utf-8"))
        if prev.get("in_git_repo") and prev.get("fingerprint"):
            unchanged = prev.get("fingerprint") == snap.get("fingerprint")
            snap["unchanged"] = unchanged
            if not unchanged:
                prev_map = {x["path"]: x["sha256"] for x in prev.get("tracked", []) + prev.get("untracked", [])}
                curr_map = {x["path"]: x["sha256"] for x in snap.get("tracked", []) + snap.get("untracked", [])}
                changed_paths = sorted(
                    p for p in set(prev_map) | set(curr_map) if prev_map.get(p) != curr_map.get(p)
                )
                snap["changed_since_baseline"] = changed_paths
    if args.out:
        out_path = Path(args.out).resolve()
        save_json_atomic(out_path, snap)
        snap["saved_to"] = str(out_path)
    return snap


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="council.py", description="Orca Council helper CLI")
    p.add_argument("--orca-cli", default=None, help="Explicit Orca CLI path")
    p.add_argument("--worktree", default=None, help="Optional Orca worktree selector for model discovery")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("discover", help="Discover installed Orca agents, models, efforts, and families")

    cfg = sub.add_parser("config", help="View or edit independent per-role model and effort configuration")
    cfg_sub = cfg.add_subparsers(dest="config_cmd", required=True)

    c_show = cfg_sub.add_parser("show", help="Show current configuration and validate against Orca")
    c_show.add_argument("--offline", action="store_true", help="Skip live Orca validation")

    c_set = cfg_sub.add_parser("set", help="Set one role's model and/or reasoning effort independently")
    c_set.add_argument("--role", choices=ROLES, default=None)
    c_set.add_argument("--agent", default=None)
    c_set.add_argument("--model", default=None)
    c_set.add_argument("--effort", default=None, help="Per-role reasoning effort (default: inherit, or any level supported by that model)")
    c_set.add_argument("--host", action="store_true", help="Assign chair to current host")
    c_set.add_argument("--clear", action="store_true", help="Remove saved assignment for --role")
    c_set.add_argument("--same-family-ok", choices=("on", "off"), default=None)
    c_set.add_argument("--no-validate", action="store_true", help="Skip live Orca validation (testing only)")

    roles_p = sub.add_parser("roles", help="Resolve cross-family council seats and research panel")
    roles_p.add_argument("--host-agent", required=True, help="Current Orca agent id (e.g. antigravity, codex, claude)")
    roles_p.add_argument("--host-model", default=None, help="Current session model id (e.g. gemini-4-neon)")
    roles_p.add_argument("--host-effort", default=None, help="Current session reasoning effort so roles set to 'inherit' match it")
    roles_p.add_argument("--default-guest", default=None)
    roles_p.add_argument("--default-guest-effort", default=None)
    roles_p.add_argument("--researcher", default=None)
    roles_p.add_argument("--researcher-effort", default=None)
    roles_p.add_argument("--critic", default=None)
    roles_p.add_argument("--critic-effort", default=None)
    roles_p.add_argument("--chair", default=None)
    roles_p.add_argument("--chair-effort", default=None)

    vr = sub.add_parser("validate-review", help="Validate structured JSON critique or review output")
    vr.add_argument("--file", required=True, help="Path to review output file or '-' for stdin")
    vr.add_argument("--agent", default=None)
    vr.add_argument("--model", default=None)
    vr.add_argument("--effort", default=None)
    vr.add_argument("--out", default=None, help="Write validated record JSON to this path")

    sn = sub.add_parser("snapshot", help="Optional read-only Git guard (safe no-op outside Git repos)")
    sn.add_argument("--repo", required=True)
    sn.add_argument("--base", default="HEAD")
    sn.add_argument("--out", default=None)
    sn.add_argument("--compare", default=None, help="Compare against a previous snapshot JSON")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.cmd == "discover":
            result = cmd_discover(args)
        elif args.cmd == "config":
            if args.config_cmd == "show":
                result = cmd_config_show(args)
            elif args.config_cmd == "set":
                result = cmd_config_set(args)
            else:
                raise CouncilError(f"Unknown config subcommand: {args.config_cmd}")
        elif args.cmd == "roles":
            result = cmd_roles(args)
        elif args.cmd == "validate-review":
            result = cmd_validate_review(args)
        elif args.cmd == "snapshot":
            result = cmd_snapshot(args)
        else:
            raise CouncilError(f"Unknown command: {args.cmd}")
    except CouncilError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False))
        return 1

    print(json.dumps({"ok": True, **result}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
