#!/usr/bin/env python3
"""Validate the project-local Hermes skill/agent/learning setup.

Stdlib only. Run from anywhere:
    python scripts/check_hermes_project.py

Exit codes: 0 = OK, 1 = validation errors.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / ".hermes" / "skills"
AGENTS_DIR = ROOT / ".hermes" / "agents"
LEARNING_DIR = ROOT / ".hermes" / "learning"
AGENTS_MD = ROOT / "AGENTS.md"
ECOSYSTEM_DOC = ROOT / "docs" / "agent-ecosystem.md"

SKILL_REQUIRED = ("name", "description", "version", "author", "license", "platforms")
AGENT_REQUIRED_HEADINGS = ("## Role", "## Guardrails", "## Output / evidence")
LESSON_REQUIRED = (
    "date",
    "task",
    "outcome",
    "evidence",
    "root_cause",
    "lesson",
    "action",
    "status",
    "review",
)
OUTCOMES = {"success", "failure", "partial", "blocked"}
STATUSES = {"applied", "pending", "logged", "retired"}

errors: list[str] = []
warnings: list[str] = []


def parse_skill_frontmatter(path: Path) -> tuple[dict[str, str], str, str | None]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}, text, "must start with ---"
    parts = text.split("\n---\n", 1)
    if len(parts) != 2:
        return {}, text, "missing closing ---"
    fm: dict[str, str] = {}
    for line in parts[0].splitlines()[1:]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ": " in line:
            key, value = line.split(": ", 1)
            fm[key.strip()] = value.strip().strip('"').strip("'")
    return fm, parts[1], None


def parse_lesson(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    fields: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"\s*-\s*([a-z_]+):\s*(.*)\s*$", line)
        if match and match.group(1) not in fields:
            fields[match.group(1)] = match.group(2).strip()
    return fields


def check_skills() -> int:
    count = 0
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        count += 1
        fm, body, error = parse_skill_frontmatter(path)
        if error:
            errors.append(f"{path.relative_to(ROOT)}: {error}")
            continue
        name = fm.get("name", "")
        if name != path.parent.name:
            errors.append(f"{path.relative_to(ROOT)}: name '{name}' != folder '{path.parent.name}'")
        description = fm.get("description", "")
        if len(description) > 60:
            errors.append(f"{path.relative_to(ROOT)}: description is {len(description)} chars (>60)")
        if not description.endswith("."):
            errors.append(f"{path.relative_to(ROOT)}: description must end with '.'")
        for key in SKILL_REQUIRED:
            if not fm.get(key):
                errors.append(f"{path.relative_to(ROOT)}: missing frontmatter '{key}'")
        if re.search(r"(?:[A-D]:\\|/(?:home|Users)/)", body):
            errors.append(f"{path.relative_to(ROOT)}: machine-local path found in body")
        if len(body) > 30000:
            warnings.append(f"{path.relative_to(ROOT)}: body is {len(body)} chars (consider references/)")
    return count


def check_agents() -> int:
    count = 0
    for path in sorted(AGENTS_DIR.glob("*.md")):
        count += 1
        text = path.read_text(encoding="utf-8")
        for heading in AGENT_REQUIRED_HEADINGS:
            if heading not in text:
                errors.append(f"{path.relative_to(ROOT)}: missing heading '{heading}'")
    return count


def check_lessons() -> int:
    count = 0
    for path in sorted(LEARNING_DIR.glob("*.md")):
        if path.name in {"README.md", "TEMPLATE.md"}:
            continue
        count += 1
        fields = parse_lesson(path)
        rel = path.relative_to(ROOT)
        for key in LESSON_REQUIRED:
            if key not in fields or not fields[key]:
                errors.append(f"{rel}: missing/empty lesson field '{key}'")
        date = fields.get("date", "")
        if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            errors.append(f"{rel}: date must be YYYY-MM-DD")
        if fields.get("outcome") not in OUTCOMES:
            errors.append(f"{rel}: outcome must be one of {sorted(OUTCOMES)}")
        if fields.get("status") not in STATUSES:
            errors.append(f"{rel}: status must be one of {sorted(STATUSES)}")
        lesson = fields.get("lesson", "")
        if len(lesson) < 20:
            errors.append(f"{rel}: lesson is too short to be actionable")
        evidence = fields.get("evidence", "")
        if len(evidence) < 10:
            errors.append(f"{rel}: evidence is too short or missing")
    return count


def check_registry() -> None:
    if not AGENTS_MD.exists():
        errors.append("AGENTS.md: missing")
        return
    text = AGENTS_MD.read_text(encoding="utf-8")
    for needle in ("project-evolution-loop", "project-file-organization"):
        if needle not in text:
            errors.append(f"AGENTS.md: does not mention '{needle}'")
    if not ECOSYSTEM_DOC.exists():
        errors.append("docs/agent-ecosystem.md: missing")


def main() -> int:
    skills = check_skills()
    agents = check_agents()
    lessons = check_lessons()
    check_registry()

    print(f"skills: {skills}")
    print(f"agent cards: {agents}")
    print(f"lessons: {lessons}")
    for warning in warnings:
        print(f"WARN: {warning}")
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        print(f"\nFAILED: {len(errors)} error(s)")
        return 1
    print("OK: skills, agent cards, lessons, and registry are consistent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())