#!/usr/bin/env python3
"""Unit tests for scripts/council.py (no network, no live Orca required)."""
from __future__ import annotations

import json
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
            {"agent": "antigravity", "model": "gemini-pro-orchestrator-neon", "effort": "inherit"},
        )
        self.assertTrue(ok)
        self.assertIsNone(err)

        ok, err = council.validate_seat(
            self.catalog,
            {"agent": "codex", "model": "gpt-6.3-astra", "effort": "max"},
        )
        self.assertTrue(ok)
        self.assertIsNone(err)

        ok, err = council.validate_seat(self.catalog, {"agent": "codex", "effort": "high"})
        self.assertFalse(ok)
        self.assertIn("requires --model", err or "")

    def test_per_role_independent_model_and_effort_config(self) -> None:
        cfg = {"version": 2, "same_family_ok": False, "roles": {}}
        cfg = council.apply_config_set(
            cfg, self.catalog, role="default_guest", agent="codex", model="gpt-6.2-sol", effort="low"
        )
        cfg = council.apply_config_set(
            cfg, self.catalog, role="reviewer", agent="codex", model="gpt-6.3-astra", effort="max"
        )
        cfg = council.apply_config_set(cfg, self.catalog, role="builder", as_host=True)
        cfg = council.apply_config_set(
            cfg, self.catalog, role="inspector", agent="antigravity", model="claude-opus-5-5", effort="high"
        )
        cfg = council.apply_config_set(
            cfg, self.catalog, role="tiebreaker", agent="antigravity", model="claude-opus-5-5", effort="medium"
        )

        # Updating ONLY effort on an already-configured role preserves its model
        cfg = council.apply_config_set(cfg, self.catalog, role="reviewer", effort="xhigh")
        self.assertEqual(cfg["roles"]["reviewer"]["model"], "gpt-6.3-astra")
        self.assertEqual(cfg["roles"]["reviewer"]["effort"], "xhigh")

        # Updating effort on a host-assigned builder must fail
        with self.assertRaises(council.CouncilError):
            council.apply_config_set(cfg, self.catalog, role="builder", effort="high")

        roles = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
        )
        self.assertEqual(roles["default_guest"]["model"], "gpt-6.2-sol")
        self.assertEqual(roles["default_guest"]["effort"], "low")
        self.assertEqual(roles["reviewer"]["model"], "gpt-6.3-astra")
        self.assertEqual(roles["reviewer"]["effort"], "xhigh")
        self.assertEqual(roles["builder"]["mode"], "host")
        self.assertEqual(roles["inspector"]["model"], "claude-opus-5-5")
        self.assertEqual(roles["inspector"]["effort"], "high")
        self.assertEqual(roles["tiebreaker"]["model"], "claude-opus-5-5")
        self.assertEqual(roles["tiebreaker"]["effort"], "medium")
        self.assertTrue(roles["cold_inspector"])
        self.assertEqual(roles["same_family"], [])

    def test_resolve_roles_per_role_effort_overrides(self) -> None:
        cfg = {"version": 2, "same_family_ok": False, "roles": {}}
        roles = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            reviewer="codex/gpt-6.3-astra:max",
            builder="codex",
            builder_effort="low",
            inspector_effort="medium",
        )
        self.assertEqual(roles["reviewer"]["model"], "gpt-6.3-astra")
        self.assertEqual(roles["reviewer"]["effort"], "max")
        self.assertEqual(roles["builder"]["agent"], "codex")
        self.assertEqual(roles["builder"]["effort"], "low")
        self.assertEqual(roles["inspector"]["family"], "anthropic")
        self.assertEqual(roles["inspector"]["effort"], "medium")
        self.assertTrue(roles["cold_inspector"])

    def test_resolve_roles_three_families_cold_inspector_defaults(self) -> None:
        cfg = {"version": 2, "same_family_ok": False, "roles": {}}
        # Default effort is "inherit": xhigh passes through to codex, clamps to high on claude-opus-5-5
        roles = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="xhigh",
        )
        self.assertEqual(roles["host"]["family"], "google")
        self.assertEqual(roles["host_effort"], "xhigh")
        self.assertEqual(roles["default_guest"]["configured_effort"], "inherit")
        self.assertEqual(roles["default_guest"]["effort"], "xhigh")
        self.assertEqual(roles["reviewer"]["family"], "openai")
        self.assertEqual(roles["reviewer"]["agent"], "codex")
        self.assertEqual(roles["reviewer"]["model"], "gpt-6.3-astra")
        self.assertEqual(roles["reviewer"]["configured_effort"], "inherit")
        self.assertEqual(roles["reviewer"]["effort"], "xhigh")
        self.assertIn("--effort", roles["reviewer"]["worker_flags"])
        self.assertEqual(roles["builder"]["mode"], "host")
        self.assertEqual(roles["inspector"]["family"], "anthropic")
        self.assertEqual(roles["inspector"]["agent"], "antigravity")
        self.assertEqual(roles["inspector"]["model"], "claude-opus-5-5")
        self.assertEqual(roles["inspector"]["configured_effort"], "inherit")
        self.assertEqual(roles["inspector"]["effort"], "high")
        self.assertIn("clamped from xhigh to high", roles["inspector"]["effort_source"])
        self.assertTrue(roles["cold_inspector"])
        self.assertEqual(roles["same_family"], [])

    def test_inherit_effort_exact_match_alias_and_missing_host_effort(self) -> None:
        cfg = {"version": 2, "same_family_ok": False, "roles": {}}
        # Setting a role without --effort defaults to "inherit"
        cfg = council.apply_config_set(
            cfg, self.catalog, role="reviewer", agent="codex", model="gpt-6.3-astra"
        )
        cfg = council.apply_config_set(
            cfg, self.catalog, role="inspector", agent="antigravity", model="claude-opus-5-5", effort="inherit"
        )
        self.assertEqual(cfg["roles"]["reviewer"]["effort"], "inherit")

        # Exact match when host effort is "medium"
        med = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="medium",
        )
        self.assertEqual(med["reviewer"]["effort"], "medium")
        self.assertEqual(med["inspector"]["effort"], "medium")

        # Alias "extra" normalizes to "xhigh"
        extra = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            host_effort="Extra",
        )
        self.assertEqual(extra["reviewer"]["effort"], "xhigh")
        self.assertEqual(extra["inspector"]["effort"], "high")

        # Missing host effort omits --effort cleanly so provider default applies
        unknown = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
        )
        self.assertIsNone(unknown["reviewer"]["effort"])
        self.assertNotIn("--effort", unknown["reviewer"]["worker_flags"])
        self.assertEqual(unknown["reviewer"]["configured_effort"], "inherit")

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
            {"version": 2, "roles": {}},
            host_agent="codex",
            host_model="gpt-6.3-astra",
        )
        self.assertIn("reviewer", roles["same_family"])
        self.assertIn("inspector", roles["same_family"])
        self.assertFalse(roles["cold_inspector"])

    def test_validate_review_and_plan_hash_binding(self) -> None:
        valid = {
            "verdict": "APPROVED",
            "summary": "Plan is concrete and verifiable.",
            "findings": [
                {
                    "id": "F1",
                    "severity": "low",
                    "path": "PLAN.md",
                    "evidence": "Minor naming nit.",
                    "fix": "Optional rename.",
                }
            ],
            "coverage": ["PLAN.md", "src/app.py"],
            "limitations": ["Did not run tests directly."],
        }
        res = council.validate_review_obj(valid)
        self.assertEqual(res["verdict"], "APPROVED")

        bad = json.loads(json.dumps(valid))
        bad["findings"][0]["severity"] = "high"
        with self.assertRaises(council.CouncilError):
            council.validate_review_obj(bad)

        dup = json.loads(json.dumps(valid))
        dup["verdict"] = "REVISE"
        dup["findings"].append(dict(dup["findings"][0]))
        with self.assertRaises(council.CouncilError):
            council.validate_review_obj(dup)

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            plan = t / "PLAN.md"
            plan.write_text("# Plan v1\n", encoding="utf-8")
            review_file = t / "review.md"
            review_file.write_text(f"Notes\n```json\n{json.dumps(valid)}\n```\n", encoding="utf-8")
            approval = t / "approval.json"

            rc = council.main(
                [
                    "validate-review",
                    "--file",
                    str(review_file),
                    "--plan",
                    str(plan),
                    "--agent",
                    "codex",
                    "--model",
                    "gpt-6.3-astra",
                    "--out",
                    str(approval),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                council.main(["verify-approval", "--plan", str(plan), "--approval", str(approval)]),
                0,
            )

            plan.write_text("# Plan v2\n", encoding="utf-8")
            self.assertEqual(
                council.main(["verify-approval", "--plan", str(plan), "--approval", str(approval)]),
                1,
            )

    def test_snapshot_detects_tracked_untracked_and_mutations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
            (repo / "a.txt").write_text("hello\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            snap1 = council.compute_snapshot(repo, "HEAD")
            self.assertTrue(snap1["clean"])
            snap1_file = repo.parent / f"{repo.name}-snap1.json"
            council.save_json_atomic(snap1_file, snap1)

            try:
                snap2 = council.compute_snapshot(repo, "HEAD")
                self.assertEqual(snap1["fingerprint"], snap2["fingerprint"])

                (repo / "a.txt").write_text("changed\n", encoding="utf-8")
                (repo / "new.txt").write_text("untracked\n", encoding="utf-8")
                snap3 = council.compute_snapshot(repo, "HEAD")
                self.assertFalse(snap3["clean"])
                self.assertNotEqual(snap1["fingerprint"], snap3["fingerprint"])
                self.assertEqual([x["path"] for x in snap3["tracked"]], ["a.txt"])
                self.assertEqual([x["path"] for x in snap3["untracked"]], ["new.txt"])
            finally:
                snap1_file.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
