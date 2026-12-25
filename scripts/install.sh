#!/usr/bin/env bash
set -euo pipefail

# Symlink skills from this checkout into ~/.agents/skills and Orca agent harnesses.
# Re-running is idempotent. Pass --copy to copy files instead of symlinking.

MODE="link"
if [[ "${1:-}" == "--copy" ]]; then
  MODE="copy"
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS=(orca-council setup-orca-council)
AGENTS_DIR="${HOME}/.agents/skills"

mkdir -p "$AGENTS_DIR"

for skill in "${SKILLS[@]}"; do
  src="${REPO_ROOT}/skills/${skill}"
  dst="${AGENTS_DIR}/${skill}"
  if [[ ! -f "${src}/SKILL.md" ]]; then
    echo "Missing skill source: ${src}/SKILL.md" >&2
    exit 1
  fi
  rm -rf "$dst"
  if [[ "$MODE" == "link" ]]; then
    ln -s "$src" "$dst"
  else
    cp -R "$src" "$dst"
  fi
done

HARNESS_DIRS=(
  "${HOME}/.claude/skills|../../.agents/skills"
  "${HOME}/.codex/skills|../../.agents/skills"
  "${HOME}/.cursor/skills|../../.agents/skills"
  "${HOME}/.gemini/config/skills|../../../.agents/skills"
)

for entry in "${HARNESS_DIRS[@]}"; do
  dir="${entry%%|*}"
  rel="${entry##*|}"
  mkdir -p "$dir"
  for skill in "${SKILLS[@]}"; do
    ln -sfn "${rel}/${skill}" "${dir}/${skill}"
  done
done

echo "Installed ${SKILLS[*]} (${MODE}) from ${REPO_ROOT}."
