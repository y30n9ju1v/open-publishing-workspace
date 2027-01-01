#!/usr/bin/env python3
"""Verify published PDFs under output/pdf/ declared in publishing/books.toml.

Checks performed per book (using poppler's pdfinfo, pdffonts, and pdftotext):
  1. File existence and non-trivial file size
  2. PDF structural integrity, page count, and page dimensions
  3. Font embedding (all fonts embedded, Korean font present for Korean books)
  4. Extracted-text scan for raw AsciiDoc/Typst markup leaks and unresolved references
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "publishing" / "books.toml"
PDF_CHECKER = ROOT / "tools" / "asciidoc-typst" / "scripts" / "check_pdf.py"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify published PDFs declared in publishing/books.toml.")
    parser.add_argument("books", nargs="*", help="Book IDs to verify (default: all in publishing/books.toml)")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any warnings are found")
    args = parser.parse_args(argv)

    for tool in ("pdfinfo", "pdffonts", "pdftotext"):
        if shutil.which(tool) is None:
            print(f"ERROR: required poppler tool `{tool}` not found on PATH", file=sys.stderr)
            return 2

    manifest = tomllib.loads(MANIFEST.read_text(encoding="utf-8"))
    books_cfg: dict[str, dict] = manifest.get("books", {})

    if args.books:
        unknown = [b for b in args.books if b not in books_cfg]
        if unknown:
            print(f"ERROR: unknown book id(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
        selected = [(b, books_cfg[b]) for b in args.books]
    else:
        selected = list(books_cfg.items())

    reports = []
    for book_id, cfg in selected:
        pdf_path = ROOT / cfg["output"]
        raw = subprocess.check_output(
            [sys.executable, str(PDF_CHECKER), "report", str(pdf_path), "--book-id", book_id],
            text=True,
        )
        reports.append(SimpleNamespace(**json.loads(raw)))

    # Print summary table
    print(f"{'Book ID':<42} {'Pages':>6} {'Size':>8} {'Fonts':>5}  Status")
    print("-" * 78)
    total_errors = 0
    total_warnings = 0
    for r in reports:
        total_errors += len(r.errors)
        total_warnings += len(r.warnings)
        if r.errors:
            status = "FAIL"
        elif r.warnings:
            status = "WARN"
        else:
            status = "PASS"
        print(f"{r.book_id:<42} {r.pages:>6d} {r.size_mb:>6.2f}MB {r.font_count:>5d}  {status}")
        for e in r.errors:
            print(f"    ERROR: {e}")
        for w in r.warnings:
            print(f"    WARN:  {w}")

    print("-" * 78)
    print(f"Verified {len(reports)} PDFs: {total_errors} error(s), {total_warnings} warning(s).")
    if total_errors > 0:
        return 1
    if args.strict and total_warnings > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
