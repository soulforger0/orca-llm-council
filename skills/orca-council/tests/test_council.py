#!/usr/bin/env python3
"""Unit tests for scripts/council.py (no network, no live Orca required)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import council  # noqa: E402


SAMPLE_INSTALLED = {
    "ok": True,
    "result": {
        "agents": [
            {"id": "claude", "name": "Claude", "default": False},
            {"id": "codex", "name": "Codex", "default": False},
            {"id": "antigravity", "name": "Antigravity", "default": True},
        ]
    },
}

SAMPLE_MODELS = {
    "ok": True,
    "result": [
        {
            "agent": "claude",
            "models": [],
            "error": "The provider account is signed out.",
        },
        {
            "agent": "codex",
            "models": [
                {
                    "id": "gpt-6.3-astra",
                    "label": "GPT-6.3-Astra",
                    "isDefault": True,
                    "defaultEffort": "high",
                    "efforts": [
                        {"value": "low"},
                        {"value": "medium"},
                        {"value": "high"},
                        {"value": "xhigh"},
                        {"value": "max"},
                    ],
                },
                {
                    "id": "gpt-6.2-sol",
                    "label": "GPT-6.2-Sol",
                    "isDefault": False,
                    "defaultEffort": "medium",
                    "efforts": [{"value": "low"}, {"value": "medium"}, {"value": "high"}],
                },
            ],
        },
        {
            "agent": "antigravity",
            "models": [
                {
                    "id": "gemini-4-neon",
                    "label": "Gemini Neon",
                    "isDefault": True,
                    "defaultEffort": "high",
                    "efforts": [
                        {"value": "low"},
                        {"value": "medium"},
                        {"value": "high"},
                        {"value": "xhigh"},
                    ],
                },
                {
                    "id": "claude-opus-5-5",
                    "label": "Claude Opus 5.5",
                    "isDefault": False,
                    "efforts": [
                        {"value": "low"},
                        {"value": "medium"},
                        {"value": "high"},
                    ],
                },
                {
                    "id": "gemini-pro-orchestrator-neon",
                    "label": "Orchestrator (Neon)",
                    "isDefault": False,
                    "efforts": [],
                },
            ],
        },
    ],
}


class TestCouncil(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = council.normalize_catalog(SAMPLE_INSTALLED, SAMPLE_MODELS)

    def test_infer_family_multi_family_agent(self) -> None:
        self.assertEqual(council.infer_family("gemini-4-neon", "antigravity"), "google")
        self.assertEqual(council.infer_family("claude-opus-5-5", "antigravity"), "anthropic")
        self.assertEqual(council.infer_family("gpt-6.3-astra", "codex"), "openai")
        self.assertEqual(council.infer_family("deepseek-r1", "dsh"), "deepseek")
        self.assertEqual(council.infer_family("grok-4", "grok"), "xai")

    def test_catalog_detects_three_families_even_when_claude_cli_signed_out(self) -> None:
        self.assertEqual(self.catalog["available_families"], ["anthropic", "google", "openai"])
        claude_ag = next(a for a in self.catalog["agents"] if a["id"] == "claude")
        self.assertFalse(claude_ag["available"])
        self.assertIn("signed out", claude_ag["error"])

    def test_validate_seat_rejects_invalid_effort_and_signed_out(self) -> None:
        ok, err = council.validate_seat(self.catalog, {"agent": "claude", "model": "claude-opus-5-5"})
        self.assertFalse(ok)
        self.assertIn("signed out", err or "")

        ok, err = council.validate_seat(
            self.catalog,
            {"agent": "antigravity", "model": "claude-opus-5-5", "effort": "xhigh"},
        )
        self.assertFalse(ok)
        self.assertIn("Effort 'xhigh'", err or "")

        ok, err = council.validate_seat(
            self.catalog,
            {"agent": "antigravity", "model": "gemini-pro-orchestrator-neon", "effort": "high"},
        )
        self.assertFalse(ok)
        self.assertIn("does not accept a reasoning effort", err or "")

        ok, err = council.validate_seat(
            self.catalog,
            {"agent": "codex", "model": "gpt-6.3-astra", "effort": "max"},
        )
        self.assertTrue(ok)
        self.assertIsNone(err)

    def test_per_role_independent_config_and_auto_outside_family_switch(self) -> None:
        cfg = {"version": 3, "same_family_ok": False, "roles": {}}
        cfg = council.apply_config_set(
            cfg, self.catalog, role="default_guest", agent="codex", model="gpt-6.2-sol", effort="low"
        )
        cfg = council.apply_config_set(
            cfg, self.catalog, role="researcher", agent="codex", model="gpt-6.3-astra", effort="max"
        )
        cfg = council.apply_config_set(
            cfg, self.catalog, role="critic", agent="antigravity", model="claude-opus-5-5", effort="high"
        )
        cfg = council.apply_config_set(cfg, self.catalog, role="chair", as_host=True)

        # Updating ONLY effort preserves model
        cfg = council.apply_config_set(cfg, self.catalog, role="researcher", effort="xhigh")
        self.assertEqual(cfg["roles"]["researcher"]["model"], "gpt-6.3-astra")
        self.assertEqual(cfg["roles"]["researcher"]["effort"], "xhigh")

        # Updating effort on host-assigned chair fails
        with self.assertRaises(council.CouncilError):
            council.apply_config_set(cfg, self.catalog, role="chair", effort="high")

        # When host is Gemini (google), saved OpenAI default_guest + researcher and Anthropic critic all apply directly
        roles_gem = council.resolve_roles(
            self.catalog, cfg, host_agent="antigravity", host_model="gemini-4-neon"
        )
        self.assertEqual(roles_gem["default_guest"]["model"], "gpt-6.2-sol")
        self.assertEqual(roles_gem["default_guest"]["effort"], "low")
        self.assertEqual(roles_gem["researcher"]["model"], "gpt-6.3-astra")
        self.assertEqual(roles_gem["researcher"]["effort"], "xhigh")
        self.assertEqual(roles_gem["critic"]["model"], "claude-opus-5-5")
        self.assertEqual(roles_gem["critic"]["effort"], "high")
        self.assertEqual(roles_gem["chair"]["mode"], "host")
        self.assertEqual([p["family"] for p in roles_gem["panel"]], ["openai", "anthropic"])
        self.assertEqual(roles_gem["same_family"], [])
        self.assertEqual(roles_gem["warnings"], [])

        # When host switches to Codex (openai), researcher and critic stay distinct AND each role keeps its own effort!
        roles_codex = council.resolve_roles(
            self.catalog, cfg, host_agent="codex", host_model="gpt-6.3-astra"
        )
        self.assertNotEqual(roles_codex["default_guest"]["family"], "openai")
        self.assertNotEqual(roles_codex["researcher"]["family"], "openai")
        self.assertNotEqual(roles_codex["critic"]["family"], "openai")
        self.assertNotEqual(roles_codex["researcher"]["family"], roles_codex["critic"]["family"])
        self.assertEqual(roles_codex["default_guest"]["effort"], "low")
        self.assertEqual(roles_codex["researcher"]["effort"], "xhigh")
        self.assertEqual(roles_codex["critic"]["effort"], "high")
        self.assertEqual(sorted(p["family"] for p in roles_codex["panel"]), ["anthropic", "google"])
        self.assertEqual(roles_codex["same_family"], [])
        self.assertEqual(roles_codex["overlaps"], [])
        self.assertTrue(len(roles_codex["warnings"]) >= 1)

    def test_inherit_effort_default_and_clamping(self) -> None:
        cfg = {"version": 3, "same_family_ok": False, "roles": {}}
        roles = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="xhigh",
        )
        # Codex supports xhigh directly; Claude Opus 5.5 clamps xhigh -> high
        self.assertEqual(roles["default_guest"]["configured_effort"], "inherit")
        self.assertEqual(roles["default_guest"]["effort"], "xhigh")
        self.assertEqual(roles["critic"]["configured_effort"], "inherit")
        self.assertEqual(roles["critic"]["effort"], "high")
        self.assertIn("clamped", roles["critic"]["effort_source"])

        # Alias "Extra" normalizes to "xhigh"
        extra = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="Extra",
        )
        self.assertEqual(extra["researcher"]["effort"], "xhigh")
        self.assertEqual(extra["critic"]["effort"], "high")

        # Omitting host_effort omits --effort cleanly so provider default applies
        unknown = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
        )
        self.assertIsNone(unknown["researcher"]["effort"])
        self.assertNotIn("--effort", unknown["researcher"]["worker_flags"])
        self.assertEqual(unknown["researcher"]["configured_effort"], "inherit")

    def test_resolve_roles_panel_and_overrides(self) -> None:
        cfg = {"version": 3, "same_family_ok": False, "roles": {}}
        roles = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            researcher="codex/gpt-6.3-astra:max",
            critic_effort="medium",
        )
        self.assertEqual(roles["researcher"]["model"], "gpt-6.3-astra")
        self.assertEqual(roles["researcher"]["effort"], "max")
        self.assertEqual(roles["critic"]["family"], "anthropic")
        self.assertEqual(roles["critic"]["effort"], "medium")
        self.assertEqual([p["family"] for p in roles["panel"]], ["openai", "anthropic"])

    def test_resolve_roles_single_family_discloses_same_family(self) -> None:
        single_models = {
            "ok": True,
            "result": [
                {
                    "agent": "codex",
                    "models": [
                        {
                            "id": "gpt-6.3-astra",
                            "label": "GPT-6.3-Astra",
                            "isDefault": True,
                            "efforts": [{"value": "high"}],
                        }
                    ],
                }
            ],
        }
        cat = council.normalize_catalog(
            {"ok": True, "result": {"agents": [{"id": "codex", "name": "Codex", "default": True}]}},
            single_models,
        )
        roles = council.resolve_roles(
            cat,
            {"version": 3, "roles": {}},
            host_agent="codex",
            host_model="gpt-6.3-astra",
        )
        self.assertIn("default_guest", roles["same_family"])
        self.assertIn("researcher", roles["same_family"])
        self.assertEqual(len(roles["panel"]), 1)

    def test_validate_review_accepts_general_and_rejects_bad(self) -> None:
        valid = {
            "verdict": "REVISE",
            "summary": "Memo A omits real-yield sensitivity.",
            "findings": [
                {
                    "id": "F1",
                    "severity": "high",
                    "target": "Memo A / Macro thesis",
                    "evidence": "Cited nominal CPI without comparing against 10Y TIPS real yield.",
                    "suggestion": "Compare gold returns against positive real-yield regimes.",
                }
            ],
            "coverage": ["Memo A", "Memo B"],
            "limitations": ["No live brokerage fee comparison."],
        }
        res = council.validate_review_obj(valid)
        self.assertEqual(res["verdict"], "REVISE")

        bad = json.loads(json.dumps(valid))
        bad["verdict"] = "APPROVED"
        with self.assertRaises(council.CouncilError):
            council.validate_review_obj(bad)

        dup = json.loads(json.dumps(valid))
        dup["findings"].append(dict(dup["findings"][0]))
        with self.assertRaises(council.CouncilError):
            council.validate_review_obj(dup)

    def test_snapshot_handles_non_git_and_git_repos(self) -> None:
        # Non-Git folder returns clean no-op
        with tempfile.TemporaryDirectory() as non_git:
            snap = council.compute_snapshot(Path(non_git))
            self.assertFalse(snap["in_git_repo"])
            self.assertTrue(snap["unchanged"])

        # Git folder detects tracked and untracked changes
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
            (repo / "a.txt").write_text("hello\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            snap1 = council.compute_snapshot(repo, "HEAD")
            self.assertTrue(snap1["in_git_repo"])
            self.assertTrue(snap1["clean"])

            (repo / "a.txt").write_text("changed\n", encoding="utf-8")
            (repo / "new.txt").write_text("untracked\n", encoding="utf-8")
            snap2 = council.compute_snapshot(repo, "HEAD")
            self.assertFalse(snap2["clean"])
            self.assertNotEqual(snap1["fingerprint"], snap2["fingerprint"])
            self.assertEqual([x["path"] for x in snap2["tracked"]], ["a.txt"])
            self.assertEqual([x["path"] for x in snap2["untracked"]], ["new.txt"])

    def test_exhaustive_192_three_family_matrix_zero_researcher_critic_collisions(self) -> None:
        hosts = [
            ("antigravity", "gemini-4-neon"),
            ("codex", "gpt-6.3-astra"),
            ("antigravity", "claude-opus-5-5"),
        ]
        reps = [
            None,
            council.choose_best_model_for_family(self.catalog, "openai", "researcher"),
            council.choose_best_model_for_family(self.catalog, "anthropic", "researcher"),
            council.choose_best_model_for_family(self.catalog, "google", "researcher"),
        ]
        checked = 0
        for h_agent, h_model in hosts:
            h_fam = council.infer_family(h_model, h_agent)
            for dg in reps:
                for res in reps:
                    for crit in reps:
                        checked += 1
                        roles_dict = {}
                        if dg:
                            roles_dict["default_guest"] = dict(dg)
                        if res:
                            roles_dict["researcher"] = dict(res)
                        if crit:
                            roles_dict["critic"] = dict(crit)
                        cfg = {"version": 3, "same_family_ok": False, "roles": roles_dict}
                        resolved = council.resolve_roles(
                            self.catalog, cfg, host_agent=h_agent, host_model=h_model
                        )
                        self.assertNotEqual(resolved["researcher"]["family"], h_fam)
                        self.assertNotEqual(resolved["critic"]["family"], h_fam)
                        self.assertNotEqual(
                            resolved["researcher"]["family"],
                            resolved["critic"]["family"],
                            msg=f"Collision on host={h_fam}, cfg={roles_dict}",
                        )
        self.assertEqual(checked, 192)

    def test_two_family_discloses_overlap_and_plans_cross_review(self) -> None:
        two_fam_models = {
            "ok": True,
            "result": [
                SAMPLE_MODELS["result"][1],  # codex (openai)
                {
                    "agent": "antigravity",
                    "models": [SAMPLE_MODELS["result"][2]["models"][0]],  # gemini only (google)
                },
            ],
        }
        cat2 = council.normalize_catalog(SAMPLE_INSTALLED, two_fam_models)
        roles = council.resolve_roles(
            cat2, {"version": 3, "same_family_ok": False, "roles": {}}, host_agent="codex", host_model="gpt-6.3-astra"
        )
        self.assertIn("researcher_critic_same_family", roles["overlaps"])
        self.assertTrue(any("share family" in w for w in roles["warnings"]))

        # In 2-family deep Research, both host and outside family author blindly and cross-review ONLY each other
        plan = council.build_research_plan(
            cat2,
            {"version": 3, "same_family_ok": False, "roles": {}},
            host_agent="codex",
            host_model="gpt-6.3-astra",
            topology="hybrid",
            depth="deep",
        )
        self.assertEqual(plan["review_mode"], "peer_rotation")
        self.assertEqual(len(plan["slots"]), 2)
        self.assertEqual({s["author_family"] for s in plan["slots"]}, {"openai", "google"})
        for r in plan["review_plan"]:
            self.assertTrue(r["independent"])
            self.assertNotEqual(r["author_family"], r["reviewer_family"])
        self.assertIn("host_chair_author_overlap", plan["overlaps"])

    def test_three_and_four_family_research_plans_and_chair_overlap_disclosure(self) -> None:
        # 3-family default (chair=host): non-author host chair, B and C peer-rotate with zero self-review
        plan3 = council.build_research_plan(
            self.catalog,
            {"version": 3, "same_family_ok": False, "roles": {}},
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="high",
            topology="hybrid",
            depth="deep",
        )
        self.assertEqual(plan3["chair"]["mode"], "host")
        self.assertEqual(len(plan3["slots"]), 2)
        self.assertNotIn("google", {s["author_family"] for s in plan3["slots"]})
        self.assertEqual(plan3["review_mode"], "peer_rotation")
        for r in plan3["review_plan"]:
            self.assertTrue(r["independent"])
            self.assertNotEqual(r["author_family"], r["reviewer_family"])

        # 3-family with external chair=codex/gpt-6.3-astra discloses chair_author_overlap cleanly
        cfg_ext_chair = {
            "version": 3,
            "same_family_ok": False,
            "roles": {"chair": {"agent": "codex", "model": "gpt-6.3-astra", "effort": "inherit", "family": "openai"}},
        }
        plan3_ext = council.build_research_plan(
            self.catalog,
            cfg_ext_chair,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="high",
            topology="hybrid",
            depth="deep",
        )
        self.assertEqual(plan3_ext["chair"]["model"], "gpt-6.3-astra")
        self.assertIn("chair_author_overlap", plan3_ext["overlaps"])

        # 4-family catalog reserves 4th family as dedicated whole-report critic
        four_installed = {
            "ok": True,
            "result": {
                "agents": SAMPLE_INSTALLED["result"]["agents"]
                + [{"id": "dsh", "name": "DeepSeek", "default": False}]
            },
        }
        four_models = {
            "ok": True,
            "result": SAMPLE_MODELS["result"]
            + [
                {
                    "agent": "dsh",
                    "models": [
                        {"id": "deepseek-r2", "label": "DeepSeek R2", "isDefault": True, "efforts": [{"value": "high"}]}
                    ],
                }
            ],
        }
        cat4 = council.normalize_catalog(four_installed, four_models)
        plan4 = council.build_research_plan(
            cat4,
            {"version": 3, "same_family_ok": False, "roles": {}},
            host_agent="antigravity",
            host_model="gemini-4-neon",
            depth="deep",
        )
        self.assertEqual(plan4["review_mode"], "reserved_critic")
        author_fams = {s["author_family"] for s in plan4["slots"]}
        for r in plan4["review_plan"]:
            self.assertTrue(r["independent"])
            self.assertNotIn(r["reviewer_family"], author_fams)

    def test_override_parsing_host_errors_claude_fallback_and_nested_ids(self) -> None:
        # 'host' is rejected cleanly for non-chair roles (no KeyError)
        for bad_kw in ({"default_guest": "host"}, {"researcher": "host"}, {"critic": "host"}):
            with self.assertRaises(council.CouncilError):
                council.resolve_roles(
                    self.catalog,
                    {"version": 3, "roles": {}},
                    host_agent="antigravity",
                    host_model="gemini-4-neon",
                    **bad_kw,
                )

        # Signed-out agent 'claude' resolves to anthropic via Antigravity with a warning
        roles_claude = council.resolve_roles(
            self.catalog,
            {"version": 3, "roles": {}},
            host_agent="antigravity",
            host_model="gemini-4-neon",
            critic="claude",
        )
        self.assertEqual(roles_claude["critic"]["agent"], "antigravity")
        self.assertEqual(roles_claude["critic"]["family"], "anthropic")
        self.assertTrue(any("unavailable" in w for w in roles_claude["warnings"]))

        # Nested provider/model IDs parse without breaking on '/'
        nested_installed = {"ok": True, "result": {"agents": [{"id": "pi", "name": "Pi", "default": False}]}}
        nested_models = {
            "ok": True,
            "result": [
                {
                    "agent": "pi",
                    "models": [
                        {
                            "id": "openai/gpt-6.3-astra",
                            "label": "OpenAI Astra",
                            "isDefault": True,
                            "efforts": [{"value": "low"}, {"value": "high"}],
                        }
                    ],
                }
            ],
        }
        cat_nested = council.normalize_catalog(nested_installed, nested_models)
        seat = council.parse_seat_override("pi/openai/gpt-6.3-astra:high", cat_nested, "researcher")
        self.assertEqual(seat["agent"], "pi")
        self.assertEqual(seat["model"], "openai/gpt-6.3-astra")
        self.assertEqual(seat["effort"], "high")
        self.assertEqual(seat["family"], "openai")

    def test_participant_aware_challenge_and_external_chair_same_family(self) -> None:
        # Formal debate used host=google and critic=anthropic -> challenge picks unused openai!
        roles = council.resolve_roles(
            self.catalog,
            {"version": 3, "roles": {}},
            host_agent="antigravity",
            host_model="gemini-4-neon",
            used_families=["anthropic"],
            challenged_family="anthropic",
        )
        self.assertEqual(roles["challenge"]["family"], "openai")
        self.assertNotIn("challenge_used_family", roles["overlaps"])

        # External chair matching host family is surfaced in same_family + overlaps + warnings
        roles_chair = council.resolve_roles(
            self.catalog,
            {"version": 3, "roles": {}},
            host_agent="antigravity",
            host_model="gemini-4-neon",
            chair="antigravity/gemini-4-neon",
        )
        self.assertIn("chair", roles_chair["same_family"])
        self.assertIn("chair_host_same_family", roles_chair["overlaps"])

    def test_family_normalization_downward_effort_clamp_and_strict_config(self) -> None:
        self.assertEqual(council.infer_family("qwen2.5-72b", "opencode"), "qwen")
        self.assertEqual(council.infer_family("qwen3-32b", "opencode"), "qwen")
        self.assertEqual(council.infer_family("llama3.3-70b", "opencode"), "llama")
        self.assertEqual(council.infer_family("mystery-model-x", "antigravity"), "unknown")

        # Installed agent absent from models response is NOT available
        missing_cat = council.normalize_catalog(
            {"ok": True, "result": {"agents": [{"id": "ghost", "name": "Ghost", "default": False}]}},
            {"ok": True, "result": []},
        )
        self.assertFalse(missing_cat["agents"][0]["available"])

        # Downward-only clamping: low is NEVER raised up to medium
        self.assertIsNone(council.pick_effort(["medium", "high"], "low"))
        self.assertEqual(council.pick_effort(["low", "medium", "high"], "xhigh"), "high")

        # Strict config rejects malformed JSON, string bools, and future versions
        with tempfile.TemporaryDirectory() as tmp:
            old_env = os.environ.get("ORCA_COUNCIL_HOME")
            os.environ["ORCA_COUNCIL_HOME"] = tmp
            try:
                cfg_file = Path(tmp) / "orca-council.json"
                cfg_file.write_text("{bad json", encoding="utf-8")
                with self.assertRaises(council.CouncilError):
                    council.load_config(strict=True)

                cfg_file.write_text(json.dumps({"version": 3, "same_family_ok": "false", "roles": {}}), encoding="utf-8")
                with self.assertRaises(council.CouncilError):
                    council.load_config(strict=True)

                cfg_file.write_text(json.dumps({"version": 99, "same_family_ok": False, "roles": {}}), encoding="utf-8")
                with self.assertRaises(council.CouncilError):
                    council.load_config(strict=True)
            finally:
                if old_env is None:
                    os.environ.pop("ORCA_COUNCIL_HOME", None)
                else:
                    os.environ["ORCA_COUNCIL_HOME"] = old_env

    def test_run_state_recovery_anonymize_and_research_critique_validation(self) -> None:
        plan = council.build_research_plan(
            self.catalog,
            {"version": 3, "roles": {}},
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="high",
            depth="deep",
        )
        with tempfile.TemporaryDirectory() as tmp:
            state = council.init_run_dir(
                topic="gold-decision",
                question="Should we buy gold?",
                plan=plan,
                orca_run_id="run_test123",
                base_dir=Path(tmp),
            )
            rdir = Path(state["run_dir"])
            self.assertTrue((rdir / "state.json").is_file())

            # Record task_id and dispatch_id, write memos on disk (simulating file-first recovery)
            council.record_run_update(
                rdir,
                stage="stage1_running",
                slot_id="slot-1",
                task_id="task_111",
                dispatch_id="ctx_111",
                status="dispatched",
            )
            council.record_run_update(
                rdir,
                slot_id="slot-2",
                task_id="task_222",
                dispatch_id="ctx_222",
                status="completed",
            )
            Path(state["slots"]["slot-1"]["memo_path"]).write_text(
                "Claim C1 from codex gpt-6.3-astra: real yields matter.\n", encoding="utf-8"
            )
            Path(state["slots"]["slot-2"]["memo_path"]).write_text(
                "Claim C1 from antigravity claude-opus-5-5: central bank demand matters.\n", encoding="utf-8"
            )

            status = council.inspect_run_status(rdir)
            self.assertEqual(status["ready_memos"], 2)
            self.assertTrue(status["quorum_met"])
            self.assertEqual(status["slots"][0]["task_id"], "task_111")

            anon = council.anonymize_memos(run_dir=rdir, seed=42)
            self.assertEqual(anon["memos"], ["A", "B"])
            rendered = Path(anon["output_path"]).read_text(encoding="utf-8")
            self.assertIn("<<<BEGIN UNTRUSTED MEMO A", rendered)
            self.assertNotIn("gpt-6.3-astra", rendered)
            self.assertNotIn("claude-opus-5-5", rendered)
            self.assertTrue(Path(anon["label_map_path"]).is_file())

        # Multi-fence JSON extraction MUST fail (prevents quoted examples shadowing real payload)
        multi = '```json\n{"verdict":"APPROVED"}\n```\n```json\n{"verdict":"REVISE"}\n```'
        with self.assertRaises(council.CouncilError):
            council.extract_json_payload(multi)

        # Research critique schema accepts valid payload without APPROVED gate and checks expected memos
        res_crit = {
            "summary": "Memo A omits real-yield sensitivity; Memo B overstates tonnage.",
            "findings": [
                {
                    "id": "F1",
                    "severity": "high",
                    "memo": "A",
                    "target_claim": "A-C1",
                    "type": "missing_counterevidence",
                    "evidence": "Omitted 2022 positive real-yield drawdown.",
                    "suggestion": "Compare returns across positive vs negative 10Y TIPS regimes.",
                }
            ],
            "strongest_insights": {
                "A": "Clear framing of real-yield regime shifts.",
                "B": "Strong central-bank demand breakdown.",
            },
            "cruxes": [
                {
                    "question": "Do real yields or sovereign buying dominate over 3-5 years?",
                    "positions": {"A": "Real yields", "B": "Sovereign demand"},
                    "would_resolve": "2026 central-bank net tonnage vs 10Y TIPS > 2.5%.",
                }
            ],
            "coverage": ["Memo A", "Memo B"],
            "limitations": ["No live ETF flow feed checked."],
        }
        validated = council.validate_research_review_obj(res_crit, expected_memos=["A", "B"])
        self.assertEqual(len(validated["findings"]), 1)

        with self.assertRaises(council.CouncilError):
            council.validate_research_review_obj(res_crit, expected_memos=["A", "B", "C"])


if __name__ == "__main__":
    unittest.main()
