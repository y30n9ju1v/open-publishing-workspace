#!/usr/bin/env python3
"""Check source-only publication conventions across book submodules."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent
BOOKS = ROOT / "books"
REQUIRED_IGNORE_PATTERNS = {
    ".DS_Store",
    ".venv/",
    "venv/",
    "__pycache__/",
    "*.py[cod]",
    ".pytest_cache/",
    ".ipynb_checkpoints/",
    "*.egg-info/",
    "/*.html",
    "/*.pdf",
    "/*.epub",
    "/build/",
    "/dist/",
    "/output/",
    "/outputs/",
    ".book-typst-build.typ",
    ".probe.typ",
    ".diag.typ",
}
FORBIDDEN_TRACKED_ARTIFACTS = {
    "book.pdf",
    "book.typ",
    ".book-typst-build.typ",
    ".probe.typ",
    ".diag.typ",
}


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
    books = sorted(path for path in BOOKS.iterdir() if (path / "index.adoc").is_file())
    for book in books:
        ignore = book / ".gitignore"
        patterns = set(ignore.read_text(encoding="utf-8").splitlines()) if ignore.is_file() else set()
        missing = REQUIRED_IGNORE_PATTERNS - patterns
        if missing:
            failures.append(f"{book.name}: missing .gitignore patterns: {', '.join(sorted(missing))}")
        for artifact in sorted(FORBIDDEN_TRACKED_ARTIFACTS):
            if tracked(book, artifact):
                failures.append(f"{book.name}: tracked generated artifact: {artifact}")
    for message in failures:
        print(f"ERROR: {message}")
    if failures:
        return 1
    print(f"Checked {len(books)} books; publishing hygiene is consistent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
