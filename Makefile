.PHONY: help render render-one check verify verify-strict ci sync-submodules

UV ?= uv
BOOK ?= computer_graphics_from_scratch

help:
	@echo "Open Publishing Workspace targets:"
	@echo "  make render                      Render all books in publishing/books.toml to output/pdf/"
	@echo "  make render-one BOOK=<book_id>   Render a single book (default: $(BOOK))"
	@echo "  make check                       Run submodule publishing hygiene checks"
	@echo "  make verify                      Verify all generated PDFs (pages, fonts, markup leaks)"
	@echo "  make verify-strict               Verify PDFs and fail on warnings as well"
	@echo "  make ci                          Run hygiene check + PDF verification"
	@echo "  make sync-submodules             Initialize and update all git submodules recursively"

render:
	$(UV) run python scripts/render_books_typst.py

render-one:
	$(UV) run python scripts/render_books_typst.py $(BOOK)

check:
	$(UV) run python scripts/check_publishing_hygiene.py

verify:
	$(UV) run python scripts/verify_pdfs.py

verify-strict:
	$(UV) run python scripts/verify_pdfs.py --strict

ci: check verify

sync-submodules:
	git submodule update --init --recursive
