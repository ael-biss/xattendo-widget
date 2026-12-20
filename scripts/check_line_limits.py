#!/usr/bin/env python3
"""Audit physical line counts across all Python files in the repository."""

import argparse
import os
import sys
from typing import List, Tuple

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LIMIT = 550
SKIP_DIRS = {"__pycache__", ".venv", "venv", "dist", "build", ".git"}
SCAN_ROOTS = ("run.py", "scripts", "xattendo_widget", "tests")


def iter_python_files(repo_dir: str = REPO_DIR) -> List[str]:
    files: List[str] = []
    for entry in SCAN_ROOTS:
        path = os.path.join(repo_dir, entry)
        if os.path.isfile(path) and path.endswith(".py"):
            files.append(path)
        elif os.path.isdir(path):
            for root, dirs, names in os.walk(path):
                dirs[:] = [d for d in sorted(dirs) if d not in SKIP_DIRS]
                for name in sorted(names):
                    if name.endswith(".py"):
                        files.append(os.path.join(root, name))
    return files


def find_violations(
    limit: int = DEFAULT_LIMIT, repo_dir: str = REPO_DIR
) -> Tuple[int, List[Tuple[int, str]]]:
    files = iter_python_files(repo_dir)
    violations: List[Tuple[int, str]] = []
    for path in files:
        with open(path, "r", encoding="utf-8") as f:
            count = len(f.readlines())
        if count > limit:
            rel = os.path.relpath(path, repo_dir)
            violations.append((count, rel))
    violations.sort(key=lambda item: (-item[0], item[1]))
    return len(files), violations


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Python file line count limits.")
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help="Maximum allowed physical lines per file",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with status 1 if any file exceeds the limit",
    )
    args = parser.parse_args()

    total, violations = find_violations(limit=args.limit)
    if not violations:
        print(f"OK: All {total} Python files are <= {args.limit} lines.")
        return 0

    print(
        f"Line-limit audit: {len(violations)}/{total} Python files exceed {args.limit} lines:"
    )
    for count, rel in violations:
        print(f"  {count:5d}  {rel}")
    return 1 if args.strict else 0


if __name__ == "__main__":
    sys.exit(main())
