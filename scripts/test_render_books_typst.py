from __future__ import annotations

import unittest

from render_books_typst import (
    BROKEN_ASCII_IDENTIFIER,
    long_code_identifiers,
    normalize_pdf_font_name,
)


class PublishingPostflightTests(unittest.TestCase):
    def test_collects_only_long_identifiers_from_code_blocks(self) -> None:
        document = {
            "blocks": [
                {
                    "type": "section",
                    "blocks": [
                        {
                            "type": "code",
                            "code": (
                                "short_name\n"
                                "this_identifier_is_deliberately_long_enough_for_copy_validation"
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": "this_prose_identifier_is_deliberately_long_but_not_code",
                        },
                    ],
                }
            ]
        }
        self.assertEqual(
            long_code_identifiers(document),
            {"this_identifier_is_deliberately_long_enough_for_copy_validation"},
        )

    def test_detects_a_zero_width_break_inside_an_ascii_identifier(self) -> None:
        self.assertIsNotNone(BROKEN_ASCII_IDENTIFIER.search("identifier_\u200bcontinued"))
        self.assertIsNone(BROKEN_ASCII_IDENTIFIER.search("문장…\u200b)"))

    def test_removes_only_a_pdf_subset_prefix(self) -> None:
        self.assertEqual(
            normalize_pdf_font_name("ABCDEF+KoPubWorldDotumPM-Identity-H"),
            "KoPubWorldDotumPM-Identity-H",
        )
        self.assertEqual(normalize_pdf_font_name("D2Coding"), "D2Coding")


if __name__ == "__main__":
    unittest.main()
