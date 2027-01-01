# Publishing pipeline

The workspace owns publication policy; book submodules own manuscripts and
book-specific examples. Generated PDFs are written to `output/pdf/<book>/`
and EPUB 3 files to `output/epub/<book>/`, never back into a submodule.
Final PDFs in `output/pdf/` are versioned with the workspace so a checkout
contains the latest published editions.

The entire `AsciiDoc → SafeDocument v4 → Typst / EPUB 3` pipeline lives inside
the standalone `tools/asciidoc-typst` package (`asciidoc-typst` Rust CLI):

1. `asciidoc-typst` invokes Asciidoctor (`docbook5`) and parses the semantic
   tree into `SafeDocument` v4 (`docbook_reader.rs`).
2. `typst_writer.rs` renders `SafeDocument` to `.typ` (compiled to PDF by Typst).
3. `epub_writer.rs` renders the same `SafeDocument` to standards-compliant
   EPUB 3.0 (`.epub`) with Presentation MathML and bundled local assets.

Build a book as PDF, EPUB 3, or both from the workspace root:

```sh
uv run python scripts/render_books_typst.py computer_vision
uv run python scripts/render_books_epub.py computer_vision
uv run python scripts/render_books_typst.py --format both computer_vision
```

The CLI build uses the checked-in Cargo lockfile. Pass `--offline` to either
script when the Cargo dependency cache is already populated.

The CLI validates EPUB packages as part of rendering and exposes
`asciidoc-typst validate-epub <file.epub>` for existing files. The workspace PDF
commands delegate per-file checks to `tools/asciidoc-typst/scripts/check_pdf.py`
and use the manifest to select books and summarize results.

Run the publication hygiene checks:

```sh
python3 scripts/check_publishing_hygiene.py
```
