#!/usr/bin/env python3
"""Focused regression tests for publication text normalization."""

import unittest

from docbook_to_safe_document import protect_korean_line_breaks


class KoreanLineBreakTests(unittest.TestCase):
    def test_keeps_reference_label_with_its_number(self) -> None:
        self.assertEqual(protect_korean_line_breaks("그림 15와 표 2"), "그림\u00a015와 표\u00a02")

    def test_keeps_numeric_measurement_with_its_unit(self) -> None:
        self.assertEqual(protect_korean_line_breaks("10 ms, 170 mm, 60 Hz"), "10\u00a0ms, 170\u00a0mm, 60\u00a0Hz")

    def test_does_not_change_ordinary_word_spaces(self) -> None:
        self.assertEqual(protect_korean_line_breaks("10 methods and 그림 설명"), "10 methods and 그림 설명")


if __name__ == "__main__":
    unittest.main()
