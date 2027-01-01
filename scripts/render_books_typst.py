#!/usr/bin/env python3
"""Render workspace books to PDF and/or EPUB 3 using the standalone asciidoc-typst CLI."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

import typst


WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = WORKSPACE_ROOT / "publishing" / "books.toml"
CLI_MANIFEST = WORKSPACE_ROOT / "tools" / "asciidoc-typst" / "rust" / "Cargo.toml"
CLI_BINARY = (
    WORKSPACE_ROOT
    / "tools"
    / "asciidoc-typst"
    / "rust"
    / "target"
    / "release"
    / "asciidoc-typst"
)
FONT_PATHS = [
    str(Path.home() / "Library" / "Fonts"),
    "/Library/Fonts",
    "/System/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
]
RAW_PDF_TOKENS = re.compile(
    r"latexmath:|stem:\[|include::|<<[A-Za-z0-9_.:-]+(?:,[^>\n]+)?>>"
)
RAW_PDF_TOKENS_ALLOW_TUPLES = re.compile(
    r"latexmath:|stem:\[|include::|<<(?:ch|sec|fig|tbl|app|eq)-[A-Za-z0-9_.:-]+(?:,[^>\n]+)?>>"
)
BROKEN_ASCII_IDENTIFIER = re.compile(r"[A-Za-z0-9_]\u200b[A-Za-z0-9_]")
LONG_CODE_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{47,}")
MAX_INLINE_CODE_CHARS = 120
PREFERRED_PDF_FONT_PREFIXES = (
    "KoPubWorldDotum",
    "D2Coding",
    "NewCMMath",
)
READING_PROFILES: dict[str, dict[str, Any]] = {
    "screen-reference": {
        "body_justification": False,
        "word_spacing_em": 0.0,
        "first_line_indent_em": 0.0,
        "running_header_font_size_pt": 8.0,
        "page_number_font_size_pt": 8.0,
    }
}


def load_manifest() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    with MANIFEST_PATH.open("rb") as stream:
        data = tomllib.load(stream)
    return data.get("defaults", {}), data.get("books", {})


def publication_options(defaults: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    profile_id = config.get(
        "reading_profile",
        defaults.get("reading_profile", "screen-reference"),
    )
    if profile_id not in READING_PROFILES:
        raise ValueError(f"unknown reading profile: {profile_id}")
    values = READING_PROFILES[profile_id] | defaults | {
        key: value
        for key, value in config.items()
        if key not in {
            "source",
            "output",
            "epub_output",
            "cover_title",
            "cover_subtitle",
            "cover_author",
            "cover_translator",
        }
    }
    return {
        "tocDepth": values.get("toc_depth", 2),
        "fontProfile": values.get("font_profile", "korean-technical"),
        "baseFontSizePt": values.get("base_font_size_pt", 9.75),
        "codeFontSizePt": values.get("code_font_size_pt", 8.6),
        "codeLineNumbers": values.get("code_line_numbers", False),
        "codeWrap": values.get("code_wrap", True),
        "codeTabSize": values.get("code_tab_size", 4),
        "listingCaptionPosition": values.get("listing_caption_position", "above"),
        "lineHeight": values.get("line_height", 1.66),
        "letterSpacingEm": values.get("letter_spacing_em", 0.015),
        "paragraphSpacingEm": values.get("paragraph_spacing_em", 0.50),
        "wordSpacingEm": values.get("word_spacing_em", 0.0),
        "firstLineIndentEm": values.get("first_line_indent_em", 0.0),
        "bodyJustification": values.get("body_justification", False),
        "runningHeaderFontSizePt": values.get("running_header_font_size_pt", 8.0),
        "pageNumberFontSizePt": values.get("page_number_font_size_pt", 8.0),
        "facingPages": values.get("facing_pages", True),
        "chapterStartsOnNewPage": values.get("chapter_starts_on_new_page", True),
        "listOfFigures": values.get("list_of_figures", False),
        "listOfTables": values.get("list_of_tables", False),
        "pageWidth": values.get("page_width", "170mm"),
        "pageHeight": values.get("page_height", "240mm"),
        "marginTop": values.get("margin_top", "18mm"),
        "marginInside": values.get("margin_inside", "22mm"),
        "marginOutside": values.get("margin_outside", "16mm"),
        "marginBottom": values.get("margin_bottom", "22mm"),
    }


def build_cli() -> None:
    subprocess.run(
        [
            "cargo",
            "build",
            "--release",
            "--offline",
            "--manifest-path",
            str(CLI_MANIFEST),
        ],
        cwd=WORKSPACE_ROOT,
        check=True,
    )


def long_code_identifiers(document: dict[str, Any]) -> set[str]:
    identifiers: set[str] = set()

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            if value.get("type") == "code" and isinstance(value.get("code"), str):
                identifiers.update(LONG_CODE_IDENTIFIER.findall(value["code"]))
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(document)
    return identifiers


def suspicious_inline_code(document: dict[str, Any]) -> list[str]:
    """Find inline code spans likely produced by a swallowed closing marker."""
    fragments: list[str] = []

    def visit(value: Any) -> None:
        if isinstance(value, dict):
            inline = value.get("value")
            if (
                value.get("type") == "code"
                and isinstance(inline, str)
                and len(inline) > MAX_INLINE_CODE_CHARS
            ):
                fragments.append(inline)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(document)
    return fragments


def validate_pdf_text(
    pdf_path: Path,
    expected_code_identifiers: set[str],
    allow_angle_tuples: bool = False,
) -> None:
    result = subprocess.run(
        ["pdftotext", str(pdf_path), "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    pattern = RAW_PDF_TOKENS_ALLOW_TUPLES if allow_angle_tuples else RAW_PDF_TOKENS
    match = pattern.search(result.stdout)
    if match:
        excerpt = result.stdout[max(0, match.start() - 60): match.end() + 60].replace("\n", " ")
        raise RuntimeError(f"raw AsciiDoc token remained in {pdf_path}: {excerpt}")
    broken = BROKEN_ASCII_IDENTIFIER.search(result.stdout)
    if broken:
        excerpt = result.stdout[max(0, broken.start() - 60): broken.end() + 60].replace("\n", " ")
        raise RuntimeError(f"zero-width break corrupted an identifier in {pdf_path}: {excerpt}")
    missing = sorted(token for token in expected_code_identifiers if token not in result.stdout)
    if missing:
        raise RuntimeError(
            f"code copy fidelity failed in {pdf_path}; missing identifiers: "
            f"{', '.join(missing[:5])}"
        )


def validate_epub(epub_path: Path) -> None:
    """Validate EPUB 3 archive structure, manifest items, and XML well-formedness."""
    with zipfile.ZipFile(epub_path) as zf:
        infos = zf.infolist()
        if not infos or infos[0].filename != "mimetype":
            raise RuntimeError(f"{epub_path}: first ZIP entry must be 'mimetype'")
        if infos[0].compress_type != zipfile.ZIP_STORED:
            raise RuntimeError(f"{epub_path}: 'mimetype' must be stored uncompressed")
        if zf.read("mimetype") != b"application/epub+zip":
            raise RuntimeError(f"{epub_path}: invalid mimetype content")
        names = set(zf.namelist())
        for name in names:
            if name.endswith((".xml", ".opf", ".xhtml")):
                ET.fromstring(zf.read(name))
        opf = ET.fromstring(zf.read("OEBPS/content.opf"))
        ns = {"opf": "http://www.idpf.org/2007/opf"}
        for item in opf.findall(".//opf:manifest/opf:item", ns):
            href = "OEBPS/" + item.attrib["href"]
            if href not in names:
                raise RuntimeError(f"{epub_path}: manifest item missing from archive: {href}")


def normalize_pdf_font_name(name: str) -> str:
    return re.sub(r"^[A-Z]{6}\+", "", name)


def audit_pdf_fonts(pdf_path: Path) -> None:
    result = subprocess.run(
        ["pdffonts", str(pdf_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    fonts = {
        normalize_pdf_font_name(line.split()[0])
        for line in result.stdout.splitlines()[2:]
        if line.split()
    }
    if not any(font.startswith("KoPubWorldDotum") for font in fonts):
        raise RuntimeError(f"KoPubWorldDotum is not embedded in {pdf_path}")
    if not any(font.startswith("D2Coding") for font in fonts):
        raise RuntimeError(f"D2Coding is not embedded in {pdf_path}")
    last_resort = sorted(font for font in fonts if "LastResort" in font)
    if last_resort:
        raise RuntimeError(
            f"fallback glyph font embedded in {pdf_path}: {', '.join(last_resort)}"
        )
    unexpected = sorted(
        font
        for font in fonts
        if not font.startswith(PREFERRED_PDF_FONT_PREFIXES)
    )
    if unexpected:
        print(
            f"[WARN] {pdf_path.name}: non-profile asset fonts: "
            f"{', '.join(unexpected)}"
        )


def postprocess_typst(source: str) -> str:
    # MiTeX compatibility preamble and Typst 0.13+ symbol normalization live in
    # tools/asciidoc-typst/rust/src/typst_writer.rs.
    output: list[str] = []
    in_raw = False
    for line in source.splitlines():
        if line.strip().startswith("```"):
            in_raw = not in_raw
            output.append(line)
            continue
        if not in_raw:
            line = re.sub(r'(#raw\("(?:\\.|[^"\\])*"\))(?=[\(\[\.])', r"\1;", line)
            line = re.sub(r"(?<!\\)(\])(?=[\(\[\.])", r"\1;", line)
        output.append(line)
    return "\n".join(output) + "\n"


def cover_cli_args(config: dict[str, Any]) -> list[str]:
    args: list[str] = []
    if config.get("cover_title"):
        args.extend(["--cover-title", config["cover_title"]])
    if config.get("cover_subtitle"):
        args.extend(["--cover-subtitle", config["cover_subtitle"]])
    if config.get("cover_author"):
        args.extend(["--cover-author", config["cover_author"]])
    if config.get("cover_translator"):
        args.extend(["--cover-translator", config["cover_translator"]])
    return args


def render_book(book_id: str, defaults: dict[str, Any], config: dict[str, Any], keep_typst: bool) -> Path:
    source = (WORKSPACE_ROOT / config["source"]).resolve()
    book_dir = source.parent
    output = (WORKSPACE_ROOT / config["output"]).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    template = config.get("template", defaults.get("template", "book-serif"))

    with tempfile.TemporaryDirectory(prefix=f"publish-{book_id}-") as temporary:
        temp_dir = Path(temporary)
        options_path = temp_dir / "options.json"
        safe_json_path = temp_dir / "safe-document.json"
        options_path.write_text(
            json.dumps(publication_options(defaults, config), ensure_ascii=False),
            encoding="utf-8",
        )
        # Typst resolves document-relative assets from the source file and
        # requires the entrypoint to live below its project root. Keep this
        # transient entrypoint beside index.adoc, then remove it in finally.
        typst_path = book_dir / ".book-typst-build.typ"
        try:
            cmd = [
                str(CLI_BINARY),
                "typst",
                str(source),
                "-o",
                str(typst_path),
                "--options",
                str(options_path),
                "--template",
                template,
                "--safe-json-out",
                str(safe_json_path),
                *cover_cli_args(config),
            ]
            subprocess.run(cmd, cwd=book_dir, check=True)
            document = json.loads(safe_json_path.read_text(encoding="utf-8"))
            malformed_inline_code = suspicious_inline_code(document)
            if malformed_inline_code:
                excerpt = malformed_inline_code[0][:160].replace("\n", " ")
                raise RuntimeError(
                    "suspiciously long inline code span; check unmatched or constrained "
                    f"backticks near: {excerpt}"
                )
            typst_source = postprocess_typst(typst_path.read_text(encoding="utf-8"))
            typst_path.write_text(typst_source, encoding="utf-8")
            if keep_typst:
                (output.parent / "book.typ").write_text(typst_source, encoding="utf-8")
            else:
                (output.parent / "book.typ").unlink(missing_ok=True)
            typst.compile(
                str(typst_path),
                output=str(output),
                root=str(book_dir),
                font_paths=[path for path in FONT_PATHS if os.path.isdir(path)],
            )
            validate_pdf_text(
                output,
                long_code_identifiers(document),
                allow_angle_tuples=bool(config.get("allow_angle_tuples", False)),
            )
            audit_pdf_fonts(output)
        finally:
            typst_path.unlink(missing_ok=True)
    return output


def render_book_epub(book_id: str, defaults: dict[str, Any], config: dict[str, Any]) -> Path:
    source = (WORKSPACE_ROOT / config["source"]).resolve()
    book_dir = source.parent
    epub_rel = config.get("epub_output") or f"output/epub/{book_id}/book.epub"
    output = (WORKSPACE_ROOT / epub_rel).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=f"publish-epub-{book_id}-") as temporary:
        options_path = Path(temporary) / "options.json"
        options_path.write_text(
            json.dumps(publication_options(defaults, config), ensure_ascii=False),
            encoding="utf-8",
        )
        cmd = [
            str(CLI_BINARY),
            "epub",
            str(source),
            "-o",
            str(output),
            "--options",
            str(options_path),
            "--book-dir",
            str(book_dir),
            *cover_cli_args(config),
        ]
        subprocess.run(cmd, cwd=book_dir, check=True)
    validate_epub(output)
    return output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("books", nargs="*", help="Book IDs from publishing/books.toml")
    parser.add_argument(
        "--format",
        choices=["pdf", "epub", "both"],
        default="pdf",
        help="Output format (default: pdf)",
    )
    parser.add_argument("--keep-typst", action="store_true")
    args = parser.parse_args()
    defaults, books = load_manifest()
    targets = args.books or list(books)
    unknown = sorted(set(targets) - set(books))
    if unknown:
        parser.error(f"Unknown book IDs: {', '.join(unknown)}")
    build_cli()
    for book_id in targets:
        if args.format in {"pdf", "both"}:
            output = render_book(book_id, defaults, books[book_id], args.keep_typst)
            size_mb = output.stat().st_size / (1024 * 1024)
            print(f"[PASS] {book_id} (PDF): {output.relative_to(WORKSPACE_ROOT)} ({size_mb:.2f} MB)")
        if args.format in {"epub", "both"}:
            output = render_book_epub(book_id, defaults, books[book_id])
            size_mb = output.stat().st_size / (1024 * 1024)
            print(f"[PASS] {book_id} (EPUB): {output.relative_to(WORKSPACE_ROOT)} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
