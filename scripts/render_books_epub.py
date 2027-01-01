#!/usr/bin/env python3
"""Render workspace books to EPUB 3 using the standalone asciidoc-typst CLI."""

from __future__ import annotations

import sys

from render_books_typst import main as render_main


if __name__ == "__main__":
    sys.argv = [sys.argv[0], "--format", "epub", *sys.argv[1:]]
    raise SystemExit(render_main())
