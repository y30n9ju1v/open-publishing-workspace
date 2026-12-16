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
from dataclasses import dataclass, field
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "publishing" / "books.toml"

HARD_LEAK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("raw latexmath:[", re.compile(r"latexmath:\[")),
    ("raw stem:[", re.compile(r"\bstem:\[")),
    ("raw image::", re.compile(r"\bimage::[^\s\[]+\[")),
    ("raw include::", re.compile(r"\binclude::[^\s\[]+\[")),
    ("unresolved citation", re.compile(r"미해결 인용|Unresolved citation")),
    ("broken xref", re.compile(r"\[(?:ch|sec|fig|tbl|app)-[0-9a-zA-Z_-]+\]")),
]

WARN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("unresolved ??", re.compile(r"(?<![<?])\?\?(?![>?])")),
    ("TODO/FIXME", re.compile(r"\b(?:TODO|FIXME)\b")),
]

KOREAN_FONT_HINT = re.compile(r"(Noto|KoPub|Nanum|AppleSD|Gothic|Myeongjo|KR|CJK)", re.I)


@dataclass
class BookReport:
    book_id: str
    pdf_path: Path
    pages: int = 0
    size_mb: float = 0.0
    font_count: int = 0
    unembedded_fonts: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _run(cmd: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout, proc.stderr


def verify_pdf(book_id: str, pdf_path: Path, min_pages: int = 5) -> BookReport:
    report = BookReport(book_id=book_id, pdf_path=pdf_path)

    if not pdf_path.is_file():
        report.errors.append(f"missing PDF: {pdf_path}")
        return report

    size_bytes = pdf_path.stat().st_size
    report.size_mb = size_bytes / (1024 * 1024)
    if size_bytes < 10_240:
        report.errors.append(f"PDF unexpectedly small ({size_bytes} bytes)")

    # 1. pdfinfo
    rc, out, err = _run(["pdfinfo", str(pdf_path)])
    if rc != 0:
        report.errors.append(f"pdfinfo failed: {err.strip()}")
        return report

    m_pages = re.search(r"^Pages:\s+(\d+)", out, re.M)
    if m_pages:
        report.pages = int(m_pages.group(1))
        if report.pages < min_pages:
            report.errors.append(f"too few pages ({report.pages} < {min_pages})")
    else:
        report.errors.append("could not parse page count from pdfinfo")

    # 2. pdffonts
    rc_f, out_f, err_f = _run(["pdffonts", str(pdf_path)])
    if rc_f != 0:
        report.warnings.append(f"pdffonts failed: {err_f.strip()}")
    else:
        font_lines = out_f.splitlines()[2:]  # skip header + separator
        report.font_count = len(font_lines)
        has_korean_font = False
        for fl in font_lines:
            parts = fl.split()
            if len(parts) < 5:
                continue
            name = parts[0]
            if KOREAN_FONT_HINT.search(name):
                has_korean_font = True
            # Format: name type encoding emb sub uni object ID
            # `emb` is typically the 4th column from the end before sub/uni/obj/gen,
            # or find the first yes/no token after encoding.
            yes_no = [p for p in parts[2:] if p in ("yes", "no")]
            if yes_no and yes_no[0] == "no":
                report.unembedded_fonts.append(name)
        if report.unembedded_fonts:
            report.errors.append(
                f"unembedded fonts: {', '.join(sorted(set(report.unembedded_fonts)))}"
            )
        if report.font_count == 0:
            report.errors.append("no fonts found in PDF")

    # 3. pdftotext scan
    rc_t, text, err_t = _run(["pdftotext", str(pdf_path), "-"])
    if rc_t != 0:
        report.warnings.append(f"pdftotext failed: {err_t.strip()}")
    else:
        if len(text.strip()) < 200:
            report.errors.append("extracted text is nearly empty")
        if re.search(r"[\uac00-\ud7a3]", text) and rc_f == 0 and not has_korean_font:
            report.warnings.append("Korean text present but no recognized Korean font name in pdffonts")

        for label, pat in HARD_LEAK_PATTERNS:
            hits = pat.findall(text)
            if hits:
                report.errors.append(f"{label} ({len(hits)}x)")

        for label, pat in WARN_PATTERNS:
            hits = pat.findall(text)
            if hits:
                report.warnings.append(f"{label} ({len(hits)}x)")

        # Empty page ratio check (form feed \x0c separates pages in pdftotext)
        raw_pages = text.split("\x0c")
        if raw_pages and raw_pages[-1] == "":
            raw_pages = raw_pages[:-1]
        if len(raw_pages) >= 10:
            blank = sum(1 for p in raw_pages if not p.strip())
            if blank / len(raw_pages) > 0.15:
                report.warnings.append(f"high blank page count ({blank}/{len(raw_pages)})")

    return report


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

    reports: list[BookReport] = []
    for book_id, cfg in selected:
        pdf_path = ROOT / cfg["output"]
        reports.append(verify_pdf(book_id, pdf_path))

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
