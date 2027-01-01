from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from render_books_typst import (
    BROKEN_ASCII_IDENTIFIER,
    CLI_BINARY,
    build_cli,
    long_code_identifiers,
    normalize_pdf_font_name,
    suspicious_inline_code,
    validate_epub,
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

    def test_rejects_a_paragraph_swallowed_by_inline_code(self) -> None:
        document = {
            "blocks": [
                {
                    "type": "paragraph",
                    "inlines": [
                        {"type": "code", "value": "x" * 121},
                    ],
                }
            ]
        }
        self.assertEqual(suspicious_inline_code(document), ["x" * 121])

    def test_defines_mitex_stackrel_in_asciidoc_typst_core(self) -> None:
        writer = (
            Path(__file__).resolve().parent.parent
            / "tools"
            / "asciidoc-typst"
            / "rust"
            / "src"
            / "typst_writer.rs"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "#let stackrel(a, b) = math.attach(b, t: a)",
            writer,
        )

    def test_standalone_cli_generates_safe_json_and_valid_epub(self) -> None:
        if not CLI_BINARY.exists():
            build_cli()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            adoc = tmp_dir / "sample.adoc"
            adoc.write_text(
                "= 테스트 책\n홍길동\n:lang: ko\n\n== 첫 장\n\n실패를 `false`로 처리하고 latexmath:[x^2 + y^2 = r^2] 를 계산한다.\n",
                encoding="utf-8",
            )
            safe_json = tmp_dir / "safe.json"
            epub = tmp_dir / "book.epub"
            subprocess.run(
                [str(CLI_BINARY), "safe-json", str(adoc), "-o", str(safe_json)],
                check=True,
            )
            doc = json.loads(safe_json.read_text(encoding="utf-8"))
            self.assertEqual(doc["version"], 4)
            self.assertEqual(doc["metadata"]["title"], "테스트 책")

            subprocess.run(
                [str(CLI_BINARY), "epub", str(adoc), "-o", str(epub)],
                check=True,
            )
            validate_epub(epub)


if __name__ == "__main__":
    unittest.main()
