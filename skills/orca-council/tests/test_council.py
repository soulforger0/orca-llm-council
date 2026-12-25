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

        # When host switches to Codex (openai), default_guest and researcher auto-switch OUTSIDE openai!
        roles_codex = council.resolve_roles(
            self.catalog, cfg, host_agent="codex", host_model="gpt-6.3-astra"
        )
        self.assertNotEqual(roles_codex["default_guest"]["family"], "openai")
        self.assertNotEqual(roles_codex["researcher"]["family"], "openai")
        self.assertNotEqual(roles_codex["critic"]["family"], "openai")
        self.assertEqual(sorted(p["family"] for p in roles_codex["panel"]), ["anthropic", "google"])
        self.assertEqual(roles_codex["same_family"], [])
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


if __name__ == "__main__":
    unittest.main()
