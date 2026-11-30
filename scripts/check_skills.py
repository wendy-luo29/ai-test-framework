#!/usr/bin/env python
"""Validate the project's mounted skill library.

Checks:
- .claude/skills is present and is a git submodule worktree;
- the submodule has no uncommitted changes (no local edits to the public library);
- every skill directory has a SKILL.md with frontmatter name/description;
- frontmatter name matches the directory name and is unique;
- the submodule does not track .venv/, db_config.json or workspaces/;
- optional: user-level ~/.claude/skills does not collide with project skill names.

Usage:
    python scripts/check_skills.py
    python scripts/check_skills.py --no-check-user
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / ".claude" / "skills"
USER_SKILLS_DIR = Path.home() / ".claude" / "skills"
IGNORED_DIRS = {".git", "__pycache__", ".venv", "node_modules"}


def read_frontmatter(path: Path) -> dict[str, str]:
    """Read the small YAML frontmatter block without requiring PyYAML."""
    text = path.read_text(encoding="utf-8-sig")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}

    data: dict[str, str] = {}
    for line in text[3:end].splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip("'\"")
    return data


def run_git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(SKILLS_DIR), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def check_skills_dir(errors: list[str], warnings: list[str]) -> dict[str, str]:
    if not SKILLS_DIR.is_dir():
        errors.append(f"缺少技能目录：{SKILLS_DIR}")
        return {}

    if not (SKILLS_DIR / ".git").exists():
        errors.append(".claude/skills 不是已初始化的 submodule，请执行 git submodule update --init --recursive")
        return {}

    status = run_git("status", "--porcelain")
    if status.returncode != 0:
        errors.append(f"无法读取 .claude/skills 的 git 状态：{status.stderr.strip()}")
    elif status.stdout.strip():
        errors.append(
            "公共技能库存在未提交改动，禁止在项目内直接修改 .claude/skills：\n"
            + status.stdout.rstrip()
        )

    tracked = run_git("ls-files")
    if tracked.returncode == 0:
        for path in tracked.stdout.splitlines():
            if (
                path.endswith("db_config.json")
                or ".venv/" in path.replace("\\", "/")
                or "workspaces/" in path.replace("\\", "/")
            ):
                errors.append(f"公共技能库不应跟踪运行时文件：{path}")

    names: dict[str, str] = {}
    for child in sorted(SKILLS_DIR.iterdir()):
        if not child.is_dir() or child.name in IGNORED_DIRS:
            continue

        skill_md = child / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"技能目录缺少 SKILL.md：{child.name}")
            continue

        meta = read_frontmatter(skill_md)
        name = meta.get("name", "")
        description = meta.get("description", "")
        if not name:
            errors.append(f"{child.name}/SKILL.md 缺少 frontmatter name")
            continue
        if name != child.name:
            errors.append(f"frontmatter name={name!r} 与目录名 {child.name!r} 不一致")
        if not description:
            errors.append(f"{child.name}/SKILL.md 缺少 frontmatter description")
        if name in names:
            errors.append(f"技能名重复：{name}（{names[name]} 与 {child.name}）")
        else:
            names[name] = child.name

    if not names and not errors:
        errors.append("未找到任何 skill 目录")

    return names


def check_user_skills(names: dict[str, str], errors: list[str], warnings: list[str]) -> int:
    if not USER_SKILLS_DIR.is_dir():
        warnings.append(f"未发现用户级技能目录：{USER_SKILLS_DIR}")
        return 0

    user_names: dict[str, str] = {}
    for child in sorted(USER_SKILLS_DIR.iterdir()):
        if not child.is_dir() or child.name in IGNORED_DIRS:
            continue
        skill_md = child / "SKILL.md"
        if not skill_md.is_file():
            continue
        meta = read_frontmatter(skill_md)
        user_names[meta.get("name", child.name)] = child.name

    overlaps = sorted(set(names) & set(user_names))
    if overlaps:
        errors.append(
            "用户级技能与项目级技能重名，调用会歧义："
            + ", ".join(f"{name}（项目 {names[name]} / 用户 {user_names[name]}）" for name in overlaps)
        )
    return len(user_names)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate project skill library")
    parser.add_argument(
        "--check-user",
        action="store_true",
        default=True,
        help="同时检查 ~/.claude/skills 是否与项目技能重名（默认开启）",
    )
    parser.add_argument("--no-check-user", dest="check_user", action="store_false")
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    names = check_skills_dir(errors, warnings)
    user_count = check_user_skills(names, errors, warnings) if args.check_user else 0

    for warning in warnings:
        print(f"[warn] {warning}")
    for error in errors:
        print(f"[error] {error}")

    if errors:
        print(f"FAILED: {len(errors)} error(s)")
        return 1

    print(f"OK: {len(names)} project skill(s) validated")
    if args.check_user:
        print(f"user-level skills checked: {user_count} (no name collision)")
    print(f"skill library: {SKILLS_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
