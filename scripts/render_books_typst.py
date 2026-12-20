#!/usr/bin/env python3
"""Render workspace books through Asciidoctor AST and asciidoc-typst."""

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

import typst

from docbook_to_safe_document import convert_docbook


WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = WORKSPACE_ROOT / "publishing" / "books.toml"
CLI_MANIFEST = WORKSPACE_ROOT / "publishing" / "asciidoc_typst_cli" / "Cargo.toml"
CLI_BINARY = WORKSPACE_ROOT / "publishing" / "asciidoc_typst_cli" / "target" / "release" / "workspace-asciidoc-typst-cli"
FONT_PATHS = [
    str(Path.home() / "Library" / "Fonts"),
    "/Library/Fonts",
    "/System/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
]
RAW_PDF_TOKENS = re.compile(
    r"latexmath:|stem:\[|include::|<<[A-Za-z0-9_.:-]+(?:,[^>\n]+)?>>"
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


MITEX_PREAMBLE = r"""// MiTeX compatibility helpers for Typst 0.13+
#let diff = sym.partial
#let mitexmathbf(x) = math.bold(math.upright(x))
#let mitexmathcal(x) = math.cal(x)
#let mitexmathbb(x) = math.bb(x)
#let mitexmathfrak(x) = math.frak(x)
#let mitexmathrm(x) = math.upright(x)
#let mitexmathit(x) = math.italic(x)
#let mitexmathsf(x) = math.sans(x)
#let mitexmathtt(x) = math.mono(x)
#let mitexdisplay(x) = math.display(x)
#let mitexinline(x) = math.inline(x)
#let mitexbold(x) = math.bold(x)
#let mitexscriptstyle(x) = math.script(x)
#let mitexscriptscriptstyle(x) = math.sscript(x)
#let aligned(..args) = args.pos().join()
#let gathered(..args) = args.pos().join()
#let cases(..args) = math.cases(..args)
#let big(x) = x
#let Big(x) = x
#let bigg(x) = x
#let Bigg(x) = x
#let bigl(x) = x
#let bigr(x) = x
#let Bigl(x) = x
#let Bigr(x) = x
#let biggl(x) = x
#let biggr(x) = x
#let Biggl(x) = x
#let Biggr(x) = x
#let bigm(x) = x
#let Bigm(x) = x
#let xrightarrow(body) = math.attach(sym.arrow.r, t: body)
#let xleftarrow(body) = math.attach(sym.arrow.l, t: body)
#let xleftrightarrow(body) = math.attach(sym.arrow.l.r, t: body)
#let operatorname(x) = math.op(x)
#let pmod(x) = $(#math.op("mod") #x)$
#let bmod = math.op("mod")
#let overset(a, b) = math.attach(b, t: a)
#let stackrel(a, b) = math.attach(b, t: a)
#let underset(a, b) = math.attach(b, b: a)
#let substack(..args) = args.pos().join(linebreak())
#let boxed(x) = box(stroke: 0.5pt, inset: 2pt, x)
#let phantom(x) = hide(x)
#let quad = h(1em)
#let qquad = h(2em)
#let negthinspace = h(-0.167em)
#let thinspace = h(0.167em)
#let medspace = h(0.222em)
#let thickspace = h(0.278em)
#let dfrac(a, b) = math.display(math.frac(a, b))
#let tfrac(a, b) = math.inline(math.frac(a, b))
#let cfrac(a, b) = math.display(math.frac(a, b))
#let dsum = math.display(sym.sum)
#let dprod = math.display(sym.product)
#let sect = sym.inter
#let mitexunderbrace(..args) = math.underbrace(..args)
#let mitexoverbrace(..args) = math.overbrace(..args)
#let operatornamewithlimits(x) = math.limits(math.op(x))
#let middle(x) = math.mid(x)
#let mitexarray(arg0: none, ..args) = math.mat(delim: none, ..args)
#let frac(..args) = if args.pos().len() >= 2 { math.frac(args.pos().at(0), args.pos().at(1)) } else if args.pos().len() == 1 { args.pos().at(0) } else { none }
#let torch = (einsum: math.op("torch.einsum"))
"""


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
        ["cargo", "build", "--release", "--manifest-path", str(CLI_MANIFEST)],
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


def validate_pdf_text(pdf_path: Path, expected_code_identifiers: set[str]) -> None:
    result = subprocess.run(
        ["pdftotext", str(pdf_path), "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    match = RAW_PDF_TOKENS.search(result.stdout)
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
    output = [MITEX_PREAMBLE]
    in_raw = False
    for line in source.splitlines():
        if line.strip().startswith("```"):
            in_raw = not in_raw
            output.append(line)
            continue
        if not in_raw:
            line = re.sub(r'(#raw\("(?:\\.|[^"\\])*"\))(?=[\(\[\.])', r"\1;", line)
            line = re.sub(r"(?<!\\)(\])(?=[\(\[\.])", r"\1;", line)
            replacements = {
                "dot.circle.big": "dot.o", "dot.circle": "dot.o", "plus.circle.big": "plus.o",
                "plus.circle": "plus.o", "minus.circle.big": "minus.o", "minus.circle": "minus.o",
                "times.circle.big": "times.o", "times.circle": "times.o",
                "angle.l": "chevron.l", "angle.r": "chevron.r", "epsilon.alt": "epsilon",
                "tilde.equiv": "approx", "arrow.r.not": "arrow.r.stroked",
            }
            line = re.sub(r"\bdot\.c\b", "dot.op", line)
            for old, new in replacements.items():
                line = line.replace(old, new)
        output.append(line)
    return "\n".join(output) + "\n"


def sanitize_footnotes(source: str) -> str:
    """Make legacy footnote macros safe for Asciidoctor's attribute parser.

    Several manuscripts contain nested `[]` code/list literals inside
    `footnote:[...]`. Asciidoctor treats the first unescaped `]` as the macro
    end and can emit malformed DocBook. We retain the note as a real footnote
    and reduce unsafe nested markup to readable plain text, while preserving
    `latexmath`/`stem` spans that Asciidoctor can parse safely.
    """
    marker = "footnote:["
    output: list[str] = []
    cursor = 0
    while cursor < len(source):
        start = source.find(marker, cursor)
        if start < 0:
            output.append(source[cursor:])
            break
        output.append(source[cursor:start])
        depth = 1
        index = start + len(marker)
        escaped = False
        while index < len(source) and depth:
            char = source[index]
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "[":
                depth += 1
            elif char == "]":
                depth -= 1
            index += 1
        if depth:
            output.append(source[start:])
            break
        content = source[start + len(marker): index - 1]
        math_spans: list[str] = []

        def preserve_math(match: re.Match[str]) -> str:
            placeholder = f"ASCIIDOCTORMATHPLACEHOLDER{len(math_spans)}TOKEN"
            math_spans.append(match.group(0))
            return placeholder

        content = re.sub(r"(?:latexmath|stem):\[[^]]*\]", preserve_math, content)
        content = re.sub(r"``([^`]*)``|`([^`]*)`", lambda m: m.group(1) or m.group(2), content)
        content = re.sub(r"\*\*([^*]*)\*\*|__([^_]*)__", lambda m: m.group(1) or m.group(2), content)
        content = content.replace("[", "(").replace("]", ")")
        content = content.replace("_", r"\_").replace("*", r"\*")
        content = re.sub(r"\s+", " ", content).strip()
        for math_index, math_span in enumerate(math_spans):
            content = content.replace(
                f"ASCIIDOCTORMATHPLACEHOLDER{math_index}TOKEN",
                math_span,
            )
        if output and output[-1] and not output[-1][-1].isspace():
            output.append(" ")
        output.append(f"footnote:[{content}]")
        cursor = index
    return "".join(output)


def sanitize_legacy_markup(source: str) -> str:
    """Normalize Markdown-style emphasis outside verbatim block delimiters."""
    source = sanitize_footnotes(source)
    verbatim_delimiters = {"----", "....", "++++", "____", "|==="}
    active_delimiter: str | None = None
    output: list[str] = []
    for line in source.splitlines(keepends=True):
        stripped = line.strip()
        if stripped in verbatim_delimiters:
            active_delimiter = None if active_delimiter == stripped else stripped
            output.append(line)
            continue
        if active_delimiter is None:
            # A single backtick is constrained monospace in AsciiDoc. Its
            # closing marker is ignored when immediately followed by a Korean
            # particle (for example, `` `false`로 ``), which can swallow the
            # rest of a paragraph. Normalize legacy Markdown-style spans to
            # AsciiDoc's unconstrained double-backtick form.
            def normalize_inline_code(match: re.Match[str]) -> str:
                value = match.group(1)
                # A bare plus is also AsciiDoc's passthrough delimiter. Keep
                # it inside an explicit passthrough nested in the monospace
                # span so the operator cannot consume adjacent inline markup.
                if value == "+":
                    return "``pass:[+]``"
                return f"``{value}``"

            line = re.sub(r"(?<!`)`([^`\n]+)`(?!`)", normalize_inline_code, line)
            # Paired plus signs in ordinary prose can be interpreted as an
            # AsciiDoc passthrough span (for example, repeated mentions of
            # C++). Preserve the language name without changing its styling.
            line = re.sub(
                r"(?<!pass:\[)(?<!`)C\+\+(?!`)",
                "pass:[C++]",
                line,
            )
            # Unconstrained AsciiDoc emphasis (`**...**`, `__...__`) is valid.
            # Only drop a strong wrapper when it encloses nested code markup;
            # that legacy Markdown combination produces crossed DocBook tags.
            line = re.sub(r"\*\*([^*\n]*`[^*\n]*)\*\*", r"\1", line)
            # `_n_에` is not constrained emphasis because the closing marker
            # touches a Korean word character. Promote simple symbolic terms
            # to AsciiDoc's unconstrained form so tags cannot span paragraphs.
            line = re.sub(
                r"(?<![A-Za-z0-9_-])_([A-Za-z0-9]+)_(?![A-Za-z0-9_-])",
                r"__\1__",
                line,
            )
        output.append(line)
    return "".join(output)


def prepare_source_tree(book_dir: Path, destination: Path) -> Path:
    for source in book_dir.rglob("*.adoc"):
        relative = source.relative_to(book_dir)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(sanitize_legacy_markup(source.read_text(encoding="utf-8")), encoding="utf-8")
    return destination


def render_book(book_id: str, defaults: dict[str, Any], config: dict[str, Any], keep_typst: bool) -> Path:
    source = (WORKSPACE_ROOT / config["source"]).resolve()
    book_dir = source.parent
    output = (WORKSPACE_ROOT / config["output"]).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    template = config.get("template", defaults.get("template", "book-serif"))

    with tempfile.TemporaryDirectory(prefix=f"publish-{book_id}-") as temporary:
        temp_dir = Path(temporary)
        docbook_path = temp_dir / "book.xml"
        request_path = temp_dir / "request.json"
        source_tree = prepare_source_tree(book_dir, temp_dir / "source")
        # Typst resolves document-relative assets from the source file and
        # requires the entrypoint to live below its project root. Keep this
        # transient entrypoint beside index.adoc, then remove it in finally.
        typst_path = book_dir / ".book-typst-build.typ"
        subprocess.run(
            ["asciidoctor", "-b", "docbook5", "-o", str(docbook_path), source.name],
            cwd=source_tree,
            check=True,
        )
        request = convert_docbook(docbook_path, book_dir, template, publication_options(defaults, config))
        malformed_inline_code = suspicious_inline_code(request["document"])
        if malformed_inline_code:
            excerpt = malformed_inline_code[0][:160].replace("\n", " ")
            raise RuntimeError(
                "suspiciously long inline code span; check unmatched or constrained "
                f"backticks near: {excerpt}"
            )
        if config.get("cover_title"):
            request["cover"]["title"] = config["cover_title"]
        if config.get("cover_subtitle"):
            request["cover"]["subtitle"] = config["cover_subtitle"]
        if config.get("cover_author"):
            request["cover"]["author"] = config["cover_author"]
            request["document"]["metadata"]["author"] = config["cover_author"]
        if config.get("cover_translator"):
            translator = config["cover_translator"]
            request["cover"]["translator"] = translator
            author = request["document"]["metadata"]["author"]
            request["document"]["metadata"]["author"] = f"{author}; translated by {translator}"
        request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        try:
            subprocess.run(
                [str(CLI_BINARY), "--input", str(request_path), "--typst-out", str(typst_path)],
                cwd=book_dir,
                check=True,
            )
            typst_source = postprocess_typst(typst_path.read_text(encoding="utf-8"))
            typst_path.write_text(typst_source, encoding="utf-8")
            if keep_typst:
                (output.parent / "book.typ").write_text(typst_source, encoding="utf-8")
            else:
                # A previous diagnostic build may have used --keep-typst.
                # Normal publication builds must not leave that stale source
                # beside the PDF and make it look like a required artifact.
                (output.parent / "book.typ").unlink(missing_ok=True)
            typst.compile(
                str(typst_path),
                output=str(output),
                root=str(book_dir),
                font_paths=[path for path in FONT_PATHS if os.path.isdir(path)],
            )
            validate_pdf_text(output, long_code_identifiers(request["document"]))
            audit_pdf_fonts(output)
        finally:
            typst_path.unlink(missing_ok=True)
    return output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("books", nargs="*", help="Book IDs from publishing/books.toml")
    parser.add_argument("--keep-typst", action="store_true")
    args = parser.parse_args()
    defaults, books = load_manifest()
    targets = args.books or list(books)
    unknown = sorted(set(targets) - set(books))
    if unknown:
        parser.error(f"Unknown book IDs: {', '.join(unknown)}")
    build_cli()
    for book_id in targets:
        output = render_book(book_id, defaults, books[book_id], args.keep_typst)
        size_mb = output.stat().st_size / (1024 * 1024)
        print(f"[PASS] {book_id}: {output.relative_to(WORKSPACE_ROOT)} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
