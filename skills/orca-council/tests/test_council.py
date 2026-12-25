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

    def test_validate_seat_rejects_invalid_and_signed_out(self) -> None:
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
            {"agent": "antigravity", "model": "claude-opus-5-5", "effort": "high"},
        )
        self.assertTrue(ok)
        self.assertIsNone(err)

        ok, err = council.validate_seat(self.catalog, {"agent": "codex", "effort": "high"})
        self.assertFalse(ok)
        self.assertIn("requires --model", err or "")

    def test_resolve_roles_three_families_cold_inspector(self) -> None:
        cfg = {"version": 1, "budget": "large", "same_family_ok": False, "roles": {}}
        roles = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
        )
        self.assertEqual(roles["host"]["family"], "google")
        self.assertEqual(roles["reviewer"]["family"], "openai")
        self.assertEqual(roles["reviewer"]["agent"], "codex")
        self.assertEqual(roles["reviewer"]["model"], "gpt-6.3-astra")
        self.assertEqual(roles["reviewer"]["effort"], "xhigh")
        self.assertEqual(roles["builder"]["mode"], "host")
        # Inspector must be cold 3rd family (anthropic via antigravity/claude-opus-5-5)
        self.assertEqual(roles["inspector"]["family"], "anthropic")
        self.assertEqual(roles["inspector"]["agent"], "antigravity")
        self.assertEqual(roles["inspector"]["model"], "claude-opus-5-5")
        self.assertEqual(roles["inspector"]["effort"], "high")
        self.assertTrue(roles["cold_inspector"])
        self.assertEqual(roles["same_family"], [])

    def test_resolve_roles_delegated_builder_moves_inspector(self) -> None:
        cfg = {"version": 1, "budget": "medium", "same_family_ok": False, "roles": {}}
        roles = council.resolve_roles(
            self.catalog,
            cfg,
            host_agent="antigravity",
            host_model="gemini-4-neon",
            builder="codex",
        )
        self.assertEqual(roles["builder"]["agent"], "codex")
        self.assertEqual(roles["builder"]["family"], "openai")
        self.assertEqual(roles["builder"]["effort"], "medium")
        self.assertNotEqual(roles["inspector"]["family"], "openai")
        self.assertEqual(roles["inspector"]["family"], "anthropic")
        self.assertTrue(roles["cold_inspector"])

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
            {"version": 1, "budget": "medium", "roles": {}},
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

        # APPROVED with high finding must fail
        bad = json.loads(json.dumps(valid))
        bad["findings"][0]["severity"] = "high"
        with self.assertRaises(council.CouncilError):
            council.validate_review_obj(bad)

        # Duplicate finding IDs must fail
        dup = json.loads(json.dumps(valid))
        dup["verdict"] = "REVISE"
        dup["findings"].append(dict(dup["findings"][0]))
        with self.assertRaises(council.CouncilError):
            council.validate_review_obj(dup)

        # Plan hash approval invalidation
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

            # Mutating plan must invalidate approval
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
                # Unchanged check passes
                snap2 = council.compute_snapshot(repo, "HEAD")
                self.assertEqual(snap1["fingerprint"], snap2["fingerprint"])

                # Untracked + tracked edit changes fingerprint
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
