#!/usr/bin/env python3
"""Validate Orca Council skills, links, formatting, and unit tests."""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys


REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPO_ROOT / "skills"
REQUIRED_SKILLS = ("orca-council", "setup-orca-council")


def validate_markdown() -> list[str]:
    errors: list[str] = []
    for name in REQUIRED_SKILLS:
        skill_dir = SKILLS_ROOT / name
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"Missing {skill_md}")
            continue
        text = skill_md.read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
        if not match:
            errors.append(f"Missing YAML frontmatter in {skill_md}")
        else:
            fm = match.group(1)
            name_match = re.search(r"^name:\s*(\S+)\s*$", fm, flags=re.M)
            if not name_match or name_match.group(1) != name:
                errors.append(f"Frontmatter name mismatch in {skill_md}")
            if not re.search(r"^description:\s*\S+", fm, flags=re.M):
                errors.append(f"Missing description in {skill_md}")

        for md in sorted(skill_dir.rglob("*.md")):
            content = md.read_text(encoding="utf-8")
            if "\u2014" in content or "\u2013" in content:
                errors.append(f"Disallowed em/en dash in {md.relative_to(REPO_ROOT)}")
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", content):
                if target.startswith(("http://", "https://", "#")):
                    continue
                resolved = (md.parent / target.split("#")[0]).resolve()
                if not resolved.exists():
                    errors.append(
                        f"Broken link in {md.relative_to(REPO_ROOT)}: {target}"
                    )

    readme = REPO_ROOT / "README.md"
    if readme.is_file():
        content = readme.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", content):
            if target.startswith(("http://", "https://", "#")):
                continue
            resolved = (readme.parent / target.split("#")[0]).resolve()
            if not resolved.exists():
                errors.append(f"Broken link in README.md: {target}")

    return errors


def run_tests() -> int:
    tests_dir = SKILLS_ROOT / "orca-council" / "tests"
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", str(tests_dir), "-v"],
        cwd=REPO_ROOT,
    )
    return proc.returncode


def main() -> int:
    errors = validate_markdown()
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print("OK: skill frontmatter, links, and formatting checks passed.")
    return run_tests()


if __name__ == "__main__":
    raise SystemExit(main())
