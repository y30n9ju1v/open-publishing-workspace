# Publishing pipeline

The workspace owns publication policy; book submodules own manuscripts and
book-specific examples. Generated PDFs are written to `output/pdf/<book>/`
and never back into a submodule. Final PDFs in that directory are versioned
with the workspace so a checkout contains the latest published editions.

The pipeline is deliberately split into three stages:

1. Asciidoctor resolves includes and converts the manuscript to DocBook 5.
2. `scripts/docbook_to_safe_document.py` maps the semantic tree to the shared
   SafeDocument contract.
3. The workspace Rust adapter invokes `tools/asciidoc-typst` and Typst compiles
   the final PDF.

Build the reference book from the workspace root:

```sh
uv run python scripts/render_books_typst.py computer_graphics_from_scratch
```

Run the publication hygiene checks:

```sh
python3 scripts/check_publishing_hygiene.py
```
