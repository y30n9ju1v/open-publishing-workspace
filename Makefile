.PHONY: help render render-one render-epub render-epub-one check verify verify-strict verify-epub test ci sync-submodules

UV ?= uv
BOOK ?= computer_graphics_from_scratch

help:
	@echo "Open Publishing Workspace targets:"
	@echo "  make render                      Render all books in publishing/books.toml to output/pdf/"
	@echo "  make render-one BOOK=<book_id>   Render a single book to PDF (default: $(BOOK))"
	@echo "  make render-epub                 Render all books in publishing/books.toml to output/epub/"
	@echo "  make render-epub-one BOOK=<id>   Render a single book to EPUB 3 (default: $(BOOK))"
	@echo "  make check                       Run submodule publishing hygiene checks"
	@echo "  make verify                      Verify all generated PDFs (pages, fonts, markup leaks)"
	@echo "  make verify-strict               Verify PDFs and fail on warnings as well"
	@echo "  make verify-epub                 Verify generated EPUB 3 packages under output/epub/"
	@echo "  make test                        Run Rust and Python publishing pipeline tests"
	@echo "  make ci                          Run hygiene check + PDF verification"
	@echo "  make sync-submodules             Initialize and update all git submodules recursively"

render:
	$(UV) run python scripts/render_books_typst.py

render-one:
	$(UV) run python scripts/render_books_typst.py $(BOOK)

render-epub:
	$(UV) run python scripts/render_books_epub.py

render-epub-one:
	$(UV) run python scripts/render_books_epub.py $(BOOK)

check:
	$(UV) run python scripts/check_publishing_hygiene.py

verify:
	$(UV) run python scripts/verify_pdfs.py

verify-strict:
	$(UV) run python scripts/verify_pdfs.py --strict

verify-epub:
	$(UV) run python scripts/verify_epubs.py

test:
	cargo test --locked --manifest-path tools/asciidoc-typst/rust/Cargo.toml
	python3 -m unittest discover -s tools/asciidoc-typst/scripts -p 'test_*.py'
	$(UV) run python -m unittest discover -s scripts -p 'test_*.py'

ci: check verify

sync-submodules:
	git submodule update --init --recursive
