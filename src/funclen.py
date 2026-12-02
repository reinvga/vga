#!/usr/bin/env python3
"""Check that no Python function or method in the repository is longer than MAX_LINES lines.

Usage:
    python3 src/funclen.py [--max N] [FILE ...]

With no FILE, every Python file git knows of is checked, apart from the third-party files under
standards/ and datasheets/. A function's length counts from its first decorator (or its def line)
to its last line, its docstring, comments and blank lines included. A nested function counts
within its outer function and is also checked on its own. Exit code 0: all within the limit; 1:
at least one is longer (each is printed as file:line: name is N lines).

make typecheck runs it after mypy, and CI runs make typecheck (python-conventions.md).
"""

import argparse
import ast
import subprocess
import sys
from pathlib import Path

MAX_LINES = 120
# third-party files, not ours (python-conventions.md)
SKIP = ("standards/", "datasheets/")


def python_files() -> list[str]:
    """The Python files git knows of, without the third-party ones."""
    out = subprocess.run(["git", "ls-files", "*.py"], check=True, capture_output=True, text=True)
    return [f for f in out.stdout.split() if not f.startswith(SKIP)]


def long_functions(path: str, limit: int) -> list[tuple[int, str, int]]:
    """(line, name, length) of each function in path longer than limit lines."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"), filename=path)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            first = min([node.lineno] + [d.lineno for d in node.decorator_list])
            length = (node.end_lineno or node.lineno) - first + 1
            if length > limit:
                found.append((first, node.name, length))
    return sorted(found)


def main() -> int:
    ap = argparse.ArgumentParser(description="Python functions longer than a limit")
    ap.add_argument("--max", type=int, default=MAX_LINES, help=f"most lines a function may have ({MAX_LINES})")
    ap.add_argument("files", nargs="*", help="files to check (default: every Python file git knows of)")
    args = ap.parse_args()
    bad = 0
    for path in args.files or python_files():
        for line, name, length in long_functions(path, args.max):
            print(f"{path}:{line}: {name} is {length} lines (most {args.max})")
            bad += 1
    if bad:
        print(f"{bad} function(s) longer than {args.max} lines", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
