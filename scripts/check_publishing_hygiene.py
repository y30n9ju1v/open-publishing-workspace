#!/usr/bin/env python3
"""Check source-only publication conventions across book submodules."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent
BOOKS = ROOT / "books"
REQUIRED_IGNORE_PATTERNS = {".DS_Store"}


def tracked(book: Path, path: str) -> bool:
    result = subprocess.run(
        ["git", "-C", str(book), "ls-files", "--error-unmatch", path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def main() -> int:
    failures: list[str] = []
    warnings: list[str] = []
    books = sorted(path for path in BOOKS.iterdir() if (path / "index.adoc").is_file())
    for book in books:
        ignore = book / ".gitignore"
        patterns = set(ignore.read_text(encoding="utf-8").splitlines()) if ignore.is_file() else set()
        missing = REQUIRED_IGNORE_PATTERNS - patterns
        if missing:
            failures.append(f"{book.name}: missing .gitignore patterns: {', '.join(sorted(missing))}")
        if tracked(book, "book.pdf"):
            warnings.append(f"{book.name}: legacy tracked book.pdf (migrate to release artifact)")
    for message in failures:
        print(f"ERROR: {message}")
    for message in warnings:
        print(f"WARN:  {message}")
    if failures:
        return 1
    print(f"Checked {len(books)} books; {len(warnings)} migration warnings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
