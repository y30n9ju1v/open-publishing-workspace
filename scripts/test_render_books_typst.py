from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from render_books_typst import (
    BROKEN_ASCII_IDENTIFIER,
    long_code_identifiers,
    normalize_pdf_font_name,
    sanitize_footnotes,
    sanitize_legacy_markup,
    suspicious_inline_code,
)
from docbook_to_safe_document import Converter, normalize_docbook_checklist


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

    def test_recovers_checklist_state_without_leaking_docbook_glyphs(self) -> None:
        text, inlines, checked = normalize_docbook_checklist(
            "❏ Todo",
            [
                {"type": "text", "value": "❏ "},
                {"type": "strong", "children": [{"type": "text", "value": "Todo"}]},
            ],
        )
        self.assertEqual(text, "Todo")
        self.assertEqual(
            inlines,
            [{"type": "strong", "children": [{"type": "text", "value": "Todo"}]}],
        )
        self.assertFalse(checked)

    def test_preserves_inline_math_inside_a_sanitized_footnote(self) -> None:
        source = (
            r"Series.footnote:[See latexmath:[\frac{\pi}{4} = 1 - \frac{1}{3}] "
            r"and ``code``.]"
        )

        sanitized = sanitize_footnotes(source)

        self.assertIn(r"latexmath:[\frac{\pi}{4} = 1 - \frac{1}{3}]", sanitized)
        self.assertIn("and code.", sanitized)

    def test_promotes_markdown_code_before_a_korean_particle(self) -> None:
        self.assertEqual(
            sanitize_legacy_markup("실패를 `false`로 처리합니다."),
            "실패를 ``false``로 처리합니다.",
        )

    def test_escapes_plus_syntax_in_legacy_prose(self) -> None:
        self.assertEqual(
            sanitize_legacy_markup("C++는 `+`, `-` 연산자를 지원합니다."),
            "pass:[C++]는 ``pass:[+]``, ``-`` 연산자를 지원합니다.",
        )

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

    def test_preserves_captioned_literal_layout_as_code(self) -> None:
        root = ET.fromstring(
            """<book xmlns="http://docbook.org/ns/docbook">
            <formalpara>
              <title>Evaluation tree</title>
              <para><literallayout class="monospaced">  3
 / \\
1   2</literallayout></para>
            </formalpara>
            </book>"""
        )
        blocks = Converter(root, Path(".")).blocks_for(list(root)[0], 1)

        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0]["type"], "paragraph")
        self.assertEqual(blocks[0]["text"], "Evaluation tree")
        self.assertEqual(blocks[0]["inlines"][0]["type"], "strong")
        self.assertEqual(blocks[1]["type"], "code")
        self.assertIsNone(blocks[1]["caption"])
        self.assertEqual(blocks[1]["code"], "  3\n / \\\n1   2")

    def test_preserves_code_blocks_inside_an_exercise_paragraph(self) -> None:
        root = ET.fromstring(
            """<book xmlns="http://docbook.org/ns/docbook">
            <para role="exercise">
              <simpara><emphasis role="strong">Exercise 3.39.</emphasis> Explain.</simpara>
              <programlisting language="lean">def answer := 42</programlisting>
            </para>
            </book>"""
        )

        blocks = Converter(root, Path(".")).blocks_for(list(root)[0], 1)

        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["type"], "container")
        self.assertEqual(blocks[0]["kind"], "open")
        self.assertEqual([block["type"] for block in blocks[0]["blocks"]], ["paragraph", "code"])
        self.assertEqual(blocks[0]["blocks"][1]["language"], "lean")
        self.assertEqual(blocks[0]["blocks"][1]["code"], "def answer := 42")

    def test_does_not_duplicate_admonition_body_when_starting_with_a_list(self) -> None:
        root = ET.fromstring(
            """<book xmlns="http://docbook.org/ns/docbook">
            <note>
              <title>Pure conditions</title>
              <orderedlist>
                <listitem><simpara>Deterministic</simpara></listitem>
                <listitem><simpara>No side effects</simpara></listitem>
              </orderedlist>
              <simpara>Referential transparency holds.</simpara>
            </note>
            </book>"""
        )
        blocks = Converter(root, Path(".")).blocks_for(list(root)[0], 1)
        self.assertEqual(len(blocks), 1)
        note = blocks[0]
        self.assertEqual(note["type"], "admonition")
        self.assertEqual(note["text"], "Pure conditions")
        self.assertEqual([b["type"] for b in note["blocks"]], ["list", "paragraph"])

    def test_resolves_anchor_and_xreflabel_and_preserves_bibliography(self) -> None:
        root = ET.fromstring(
            """<book xmlns="http://docbook.org/ns/docbook">
            <chapter xml:id="ch1">
              <title>Intro</title>
              <simpara>See <xref linkend="KEY-2020"/>, <xref linkend="eq-rod"/>, and <xref linkend="sb-1"/>.</simpara>
              <informalequation xml:id="eq-rod" xreflabel="로드리게스 공식">
                <alt>R = I</alt>
              </informalequation>
              <sidebar xml:id="sb-1"><title>요약 박스</title><simpara>body</simpara></sidebar>
            </chapter>
            <bibliography xml:id="_ref">
              <title>참고문헌</title>
              <bibliodiv>
                <bibliomixed>
                  <bibliomisc><anchor xml:id="KEY-2020" xreflabel="[KEY-2020]"/>[KEY-2020] Author (2020).</bibliomisc>
                </bibliomixed>
              </bibliodiv>
            </bibliography>
            </book>"""
        )
        converter = Converter(root, Path("."))
        ch_blocks = converter.blocks_for(list(root)[0], 1)
        links = [item for item in ch_blocks[0]["blocks"][0]["inlines"] if item["type"] == "link"]
        self.assertEqual([link["children"][0]["value"] for link in links], ["[KEY-2020]", "로드리게스 공식", "요약 박스"])
        self.assertTrue(all(not link["isUnresolvedWikilink"] for link in links))

        bib_blocks = converter.blocks_for(list(root)[1], 1)
        self.assertEqual(len(bib_blocks), 1)
        self.assertEqual(bib_blocks[0]["type"], "section")
        self.assertEqual(bib_blocks[0]["level"], 1)
        self.assertEqual(bib_blocks[0]["sectionRole"], "bibliography")
        self.assertEqual(bib_blocks[0]["title"], "참고문헌")
        self.assertEqual([b["type"] for b in bib_blocks[0]["blocks"]], ["paragraph"])
        self.assertEqual(bib_blocks[0]["blocks"][0]["text"], "[KEY-2020] Author (2020).")


if __name__ == "__main__":
    unittest.main()
