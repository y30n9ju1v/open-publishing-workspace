from __future__ import annotations

import unittest
from unittest.mock import patch

from render_books_typst import build_cli, publication_options


class WorkspacePublishingTests(unittest.TestCase):
    @patch("render_books_typst.subprocess.run")
    def test_cargo_offline_mode_is_opt_in(self, run) -> None:
        build_cli()
        self.assertIn("--locked", run.call_args.args[0])
        self.assertNotIn("--offline", run.call_args.args[0])
        build_cli(offline=True)
        self.assertIn("--offline", run.call_args.args[0])

    def test_manifest_book_options_override_defaults(self) -> None:
        options = publication_options({"toc_depth": 2}, {"toc_depth": 3})
        self.assertEqual(options["tocDepth"], 3)


if __name__ == "__main__":
    unittest.main()
