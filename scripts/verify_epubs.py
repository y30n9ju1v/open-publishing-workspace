#!/usr/bin/env python3
"""Verify generated EPUB 3 packages under output/epub/ using asciidoc-typst."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import tomllib

from render_books_typst import CLI_BINARY, MANIFEST_PATH, WORKSPACE_ROOT, build_cli


def epub_path_for(book_id: str, cfg: dict) -> Path:
    epub_rel = cfg.get("epub_output") or f"output/epub/{book_id}/book.epub"
    return WORKSPACE_ROOT / epub_rel


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify generated EPUB 3 files declared in publishing/books.toml."
    )
    parser.add_argument(
        "books",
        nargs="*",
        help="Book IDs to verify (default: all existing EPUBs from publishing/books.toml)",
    )
    parser.add_argument(
        "--require-all",
        action="store_true",
        help="Fail if any book in publishing/books.toml is missing its EPUB file",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Build the CLI without network access using the local Cargo cache",
    )
    args = parser.parse_args(argv)

    manifest = tomllib.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    books_cfg: dict[str, dict] = manifest.get("books", {})

    explicit = bool(args.books)
    if explicit:
        unknown = [b for b in args.books if b not in books_cfg]
        if unknown:
            print(f"ERROR: unknown book id(s): {', '.join(unknown)}")
            return 2
        selected = [(b, books_cfg[b]) for b in args.books]
    else:
        selected = list(books_cfg.items())

    if not CLI_BINARY.is_file():
        build_cli(offline=args.offline)

    print(f"{'Book ID':<42} {'Size':>8}  Status")
    print("-" * 62)

    verified = 0
    skipped = 0
    failures = 0

    for book_id, cfg in selected:
        path = epub_path_for(book_id, cfg)
        if not path.is_file():
            if explicit or args.require_all:
                failures += 1
                print(f"{book_id:<42} {'-':>8}  FAIL")
                print(f"    ERROR: missing EPUB: {path.relative_to(WORKSPACE_ROOT)}")
            else:
                skipped += 1
                print(f"{book_id:<42} {'-':>8}  SKIP")
            continue

        size_mb = path.stat().st_size / (1024 * 1024)
        proc = subprocess.run(
            [str(CLI_BINARY), "validate-epub", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        verified += 1
        if proc.returncode == 0:
            print(f"{book_id:<42} {size_mb:>6.2f}MB  PASS")
        else:
            failures += 1
            print(f"{book_id:<42} {size_mb:>6.2f}MB  FAIL")
            msg = (proc.stderr or proc.stdout).strip()
            if msg:
                print(f"    ERROR: {msg}")

    print("-" * 62)
    print(f"Verified {verified} EPUB(s): {failures} failure(s), {skipped} skipped.")
    return 1 if failures > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
