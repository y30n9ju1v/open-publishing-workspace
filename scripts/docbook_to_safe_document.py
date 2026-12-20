#!/usr/bin/env python3
"""Convert Asciidoctor's DocBook 5 tree to SafeDocument v4.

AsciiDoc parsing belongs to Asciidoctor. This module only maps the resolved,
semantic DocBook tree into the closed data vocabulary accepted by the Typst
writer.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from typing import Any, Iterable


DB = "{http://docbook.org/ns/docbook}"
XLINK = "{http://www.w3.org/1999/xlink}href"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

def tag(node: ET.Element) -> str:
    return node.tag.rsplit("}", 1)[-1]


def child(node: ET.Element, name: str) -> ET.Element | None:
    return node.find(f"{DB}{name}")


def children(node: ET.Element, name: str) -> list[ET.Element]:
    return list(node.findall(f"{DB}{name}"))


def first_child(node: ET.Element | None, *names: str) -> ET.Element | None:
    if node is None:
        return None
    for name in names:
        found = child(node, name)
        if found is not None:
            return found
    return None


def plain_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    parts: list[str] = []

    def _collect(el: ET.Element, in_equation: bool = False, is_root: bool = False) -> None:
        name = tag(el)
        eq = in_equation or name in ("inlineequation", "equation", "informalequation")
        # Avoid duplicating equation text: Asciidoctor emits both <alt> and <mathphrase>
        if eq and name == "alt":
            if not is_root and el.tail:
                parts.append(el.tail)
            return
        if el.text:
            parts.append(el.text)
        for child_el in el:
            _collect(child_el, eq, False)
        if not is_root and el.tail:
            parts.append(el.tail)

    _collect(node, False, True)
    return "".join(parts).strip()


def loc() -> dict[str, int | None]:
    # DocBook does not preserve include-file source lines. Keep the required
    # location shape without inventing misleading locations.
    return {"line": None}


def text_inline(value: str | None) -> dict[str, str] | None:
    if not value:
        return None
    return {"type": "text", "value": value}


def merge_text_nodes(inlines: Iterable[dict[str, Any] | None]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    for inline in inlines:
        if inline is None:
            continue
        if inline.get("type") == "text" and not inline.get("value"):
            continue
        if merged and inline.get("type") == "text" and merged[-1].get("type") == "text":
            merged[-1]["value"] += inline["value"]
        else:
            merged.append(inline)
    return merged


def normalize_docbook_checklist(
    text: str,
    inlines: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]], bool | None]:
    """Recover Asciidoctor checklist state from its DocBook glyph marker."""
    marker_states = {"❏": False, "✓": True}
    checked = marker_states.get(text[:1])
    if checked is None:
        return text, inlines, None
    normalized = [dict(inline) for inline in inlines]
    if normalized and normalized[0].get("type") == "text":
        value = normalized[0].get("value", "")
        if value.startswith(text[0]):
            normalized[0]["value"] = value[1:].lstrip()
            if not normalized[0]["value"]:
                normalized.pop(0)
    return text[1:].lstrip(), normalized, checked


class Converter:
    def __init__(self, root: ET.Element, book_dir: Path):
        self.root = root
        self.book_dir = book_dir
        self.assets: list[str] = []
        self.reference_labels: dict[str, str] = {}
        self._collect_reference_labels()

    def _collect_reference_labels(self) -> None:
        counters: defaultdict[str, int] = defaultdict(int)
        labels = {
            "figure": "그림",
            "table": "표",
            "example": "예제",
            "equation": "식",
            "formalpara": "코드",
        }
        for node in self.root.iter():
            node_id = node.get(XML_ID)
            kind = tag(node)
            if kind in labels:
                counters[kind] += 1
                if node_id:
                    self.reference_labels[node_id] = f"{labels[kind]} {counters[kind]}"
            elif kind in {"chapter", "appendix", "preface", "section", "part", "sidebar"} and node_id:
                self.reference_labels[node_id] = plain_text(child(node, "title")) or node.get("xreflabel") or node_id
            elif kind == "anchor" and node_id:
                self.reference_labels[node_id] = node.get("xreflabel") or node_id
            elif node_id and node.get("xreflabel"):
                self.reference_labels[node_id] = node.get("xreflabel") or node_id

    def inlines(self, node: ET.Element | None) -> list[dict[str, Any]]:
        if node is None:
            return []
        result: list[dict[str, Any] | None] = [text_inline(node.text)]
        for item in list(node):
            kind = tag(item)
            nested = self.inlines(item)
            if kind == "emphasis":
                result.append({
                    "type": "strong" if item.get("role") == "strong" else "emphasis",
                    "children": nested,
                })
            elif kind in {"literal", "code", "filename", "command", "userinput", "computeroutput"}:
                result.append({"type": "code", "value": plain_text(item)})
            elif kind == "inlineequation":
                tex = plain_text(child(item, "alt")) or plain_text(child(item, "mathphrase"))
                result.append({"type": "math", "tex": tex})
            elif kind == "xref":
                target = item.get("linkend", "")
                label = self.reference_labels.get(target, target)
                result.append({
                    "type": "link",
                    "target": f"#{target}",
                    "children": [{"type": "text", "value": label}],
                    "hasExplicitLabel": True,
                    "referenceForm": "normal",
                    "isWikilink": False,
                    "isUnresolvedWikilink": target not in self.reference_labels,
                })
            elif kind == "link":
                target_id = item.get("linkend")
                target = f"#{target_id}" if target_id else item.get(XLINK, "")
                result.append({
                    "type": "link",
                    "target": target,
                    "children": nested or [{"type": "text", "value": target_id or target}],
                    "hasExplicitLabel": True,
                    "referenceForm": "normal",
                    "isWikilink": False,
                    "isUnresolvedWikilink": bool(target_id and target_id not in self.reference_labels),
                })
            elif kind == "footnote":
                para = first_child(item, "para", "simpara")
                result.append({"type": "footnote", "children": self.inlines(para)})
            elif kind == "superscript":
                result.append({"type": "superscript", "children": nested})
            elif kind == "subscript":
                result.append({"type": "subscript", "children": nested})
            elif kind == "phrase" and item.get("role") == "mark":
                result.append({"type": "mark", "children": nested})
            elif kind not in {"alt", "mathphrase"}:
                result.extend(nested)
            result.append(text_inline(item.tail))
        return merge_text_nodes(result)

    def paragraph(self, node: ET.Element) -> dict[str, Any]:
        inlines = self.inlines(node)
        return {
            "type": "paragraph",
            "text": plain_text(node),
            "inlines": inlines,
            "location": loc(),
        }

    def image(self, node: ET.Element) -> dict[str, Any] | None:
        image = node.find(f".//{DB}imagedata")
        if image is None:
            return None
        path = image.get("fileref", "").strip()
        if not path:
            return None
        if path not in self.assets:
            self.assets.append(path)
        phrase = node.find(f".//{DB}textobject/{DB}phrase")
        width = image.get("width") or image.get("contentwidth")
        width_percent = None
        if width and width.endswith("%"):
            try:
                width_percent = max(1, min(100, int(float(width[:-1]))))
            except ValueError:
                pass
        return {
            "type": "image",
            "id": node.get(XML_ID),
            "asset": {"kind": "document-relative", "relativePath": path},
            "alt": plain_text(phrase) or plain_text(child(node, "title")) or Path(path).stem,
            "caption": plain_text(child(node, "title")) or None,
            "widthPercent": width_percent,
            "align": None,
            "location": loc(),
        }

    def code(self, node: ET.Element) -> dict[str, Any]:
        pieces: list[str] = []
        callout_number = 0
        if node.text:
            pieces.append(node.text)
        for item in list(node):
            if tag(item) == "co":
                callout_number += 1
                pieces.append(f" <{callout_number}>")
            else:
                pieces.append(plain_text(item))
            if item.tail:
                pieces.append(item.tail)
        language = node.get("language") or node.get("role")
        return {
            "type": "code",
            "id": node.get(XML_ID),
            "caption": plain_text(child(node, "title")) or None,
            "language": language,
            "code": "".join(pieces).strip("\n"),
            "callouts": [],
            "location": loc(),
        }

    def list_block(self, node: ET.Element, ordered: bool) -> dict[str, Any]:
        items = []
        for item in children(node, "listitem"):
            first_para = first_child(item, "simpara", "para")
            text, inlines, checked = normalize_docbook_checklist(
                plain_text(first_para),
                self.inlines(first_para),
            )
            item_blocks = []
            for nested in list(item):
                if nested is first_para:
                    continue
                item_blocks.extend(self.blocks_for(nested, 1))
            items.append({
                "text": text,
                "inlines": inlines,
                "blocks": item_blocks,
                "location": loc(),
                "checked": checked,
            })
        return {"type": "list", "ordered": ordered, "items": items, "location": loc()}

    def description_list(self, node: ET.Element) -> dict[str, Any]:
        items = []
        for entry in children(node, "varlistentry"):
            term = child(entry, "term")
            list_item = child(entry, "listitem")
            first_para = first_child(list_item, "simpara", "para")
            description_blocks = []
            if list_item is not None:
                for nested in list(list_item):
                    if nested is first_para:
                        continue
                    description_blocks.extend(self.blocks_for(nested, 1))
            items.append({
                "term": plain_text(term),
                "termInlines": self.inlines(term),
                "descriptionText": plain_text(first_para),
                "descriptionInlines": self.inlines(first_para),
                "descriptionBlocks": description_blocks,
                "location": loc(),
            })
        return {"type": "descriptionList", "items": items, "location": loc()}

    def table(self, node: ET.Element) -> dict[str, Any]:
        rows: list[list[dict[str, Any]]] = []
        header_rows = node.findall(f".//{DB}thead/{DB}row")
        body_rows = node.findall(f".//{DB}tbody/{DB}row")
        all_rows = header_rows + body_rows
        if not all_rows:
            all_rows = node.findall(f".//{DB}row")
        for row in all_rows:
            cells = []
            for entry in children(row, "entry"):
                cells.append({
                    "text": plain_text(entry),
                    "inlines": self.inlines(entry),
                    "colspan": None,
                    "rowspan": None,
                    "align": entry.get("align"),
                })
            rows.append(cells)
        return {
            "type": "table",
            "id": node.get(XML_ID),
            "caption": plain_text(child(node, "title")) or None,
            "rows": rows,
            "hasHeader": bool(header_rows),
            "columnWidths": [],
            "columnAlignments": [],
            "location": loc(),
        }

    def section(self, node: ET.Element, level: int, role: str | None = None) -> dict[str, Any]:
        title = plain_text(child(node, "title"))
        body: list[dict[str, Any]] = []
        for nested in list(node):
            if tag(nested) in {"title", "info"}:
                continue
            body.extend(self.blocks_for(nested, level + 1))
        return {
            "type": "section",
            "id": node.get(XML_ID),
            "title": title,
            "level": level,
            "sectionRole": role,
            "location": loc(),
            "blocks": body,
        }

    def document_part(self, node: ET.Element, title: str) -> dict[str, Any]:
        body: list[dict[str, Any]] = []
        for nested in list(node):
            if tag(nested) in {"title", "info"}:
                continue
            body.extend(self.blocks_for(nested, 2))
        return {
            "type": "documentPart",
            "kind": "frontMatter",
            "title": title,
            "location": loc(),
            "blocks": body,
        }

    def blocks_for(self, node: ET.Element, level: int) -> list[dict[str, Any]]:
        kind = tag(node)
        if kind in {"simpara", "para", "formalpara"}:
            if kind == "formalpara":
                title = plain_text(child(node, "title"))
                para = child(node, "para")
                listing = first_child(para, "screen", "programlisting", "literallayout")
                if listing is not None:
                    converted = self.code(listing)
                    converted["id"] = node.get(XML_ID)
                    if tag(listing) == "literallayout" and title:
                        converted["caption"] = None
                        return [
                            {
                                "type": "paragraph",
                                "text": title,
                                "inlines": [{"type": "strong", "children": [{"type": "text", "value": title}]}],
                                "location": loc(),
                            },
                            converted,
                        ]
                    converted["caption"] = title or None
                    return [converted]
                inlines = ([{"type": "strong", "children": [{"type": "text", "value": title + " "}]}] if title else [])
                inlines.extend(self.inlines(para))
                return [{"type": "paragraph", "text": plain_text(node), "inlines": inlines, "location": loc()}]
            block_children = {
                "simpara",
                "para",
                "programlisting",
                "screen",
                "literallayout",
                "itemizedlist",
                "orderedlist",
                "variablelist",
                "table",
                "informaltable",
                "figure",
                "informalfigure",
                "informalequation",
                "equation",
            }
            nested_blocks = [nested for nested in list(node) if tag(nested) in block_children]
            if nested_blocks:
                body: list[dict[str, Any]] = []
                for nested in nested_blocks:
                    body.extend(self.blocks_for(nested, level))
                return [{
                    "type": "container",
                    "kind": "open",
                    "title": None,
                    "location": loc(),
                    "blocks": body,
                }]
            return [self.paragraph(node)]
        if kind == "section":
            return [self.section(node, level)]
        if kind == "chapter":
            return [self.section(node, 1)]
        if kind == "appendix":
            return [self.section(node, 1, "appendix")]
        if kind == "part":
            return [self.section(node, 1, "part")]
        if kind in {"dedication", "acknowledgments", "preface", "colophon"}:
            default_titles = {"dedication": "헌사", "acknowledgments": "감사의 글", "preface": "들어가며", "colophon": "판권"}
            return [self.document_part(node, plain_text(child(node, "title")) or default_titles[kind])]
        if kind in {"figure", "informalfigure"}:
            converted = self.image(node)
            return [converted] if converted else []
        if kind in {"programlisting", "screen", "literallayout"}:
            return [self.code(node)]
        if kind == "informalequation" or kind == "equation":
            tex = plain_text(child(node, "alt")) or plain_text(child(node, "mathphrase"))
            return [{"type": "mathBlock", "id": node.get(XML_ID), "caption": plain_text(child(node, "title")) or None, "tex": tex, "location": loc()}]
        if kind == "itemizedlist":
            return [self.list_block(node, False)]
        if kind == "orderedlist":
            return [self.list_block(node, True)]
        if kind == "variablelist":
            return [self.description_list(node)]
        if kind in {"table", "informaltable"}:
            return [self.table(node)]
        if kind in {"note", "tip", "warning", "caution", "important"}:
            title = plain_text(child(node, "title"))
            body = []
            for nested in list(node):
                if tag(nested) == "title":
                    continue
                body.extend(self.blocks_for(nested, level))
            first = body[0] if body and body[0].get("type") == "paragraph" else None
            if first is not None:
                text = f"{title}\n{first.get('text', '')}" if title else first.get("text", "")
                inlines = (
                    [{"type": "strong", "children": [{"type": "text", "value": title}]}, {"type": "text", "value": " "}] + first.get("inlines", [])
                    if title
                    else first.get("inlines", [])
                )
                blocks = body[1:]
            else:
                text = title
                inlines = [{"type": "strong", "children": [{"type": "text", "value": title}]}] if title else []
                blocks = body
            return [{
                "type": "admonition",
                "kind": kind,
                "text": text,
                "inlines": inlines,
                "blocks": blocks,
                "location": loc(),
            }]
        if kind in {"blockquote", "epigraph"}:
            para = first_child(node, "para", "simpara")
            return [{"type": "quote", "text": plain_text(para), "inlines": self.inlines(para), "blocks": [], "preserveLineBreaks": False, "attribution": plain_text(child(node, "attribution")) or None, "citation": None, "location": loc()}]
        if kind == "calloutlist":
            # The listing remains readable with numbered markers; explanations
            # are retained as an ordered list until callout association is added.
            pseudo = ET.Element(f"{DB}orderedlist")
            for callout in children(node, "callout"):
                item = ET.SubElement(pseudo, f"{DB}listitem")
                para = ET.SubElement(item, f"{DB}simpara")
                para.text = plain_text(callout)
            return [self.list_block(pseudo, True)]
        if kind in {"example", "sidebar"}:
            body = []
            for nested in list(node):
                if tag(nested) != "title":
                    body.extend(self.blocks_for(nested, level))
            return [{"type": "container", "kind": "example" if kind == "example" else "sidebar", "title": plain_text(child(node, "title")) or None, "location": loc(), "blocks": body}]
        if kind == "bibliography":
            return [self.section(node, 1, "bibliography")]
        if kind == "bibliodiv" and child(node, "title") is not None:
            return [self.section(node, level)]
        if kind == "bibliomixed":
            misc = children(node, "bibliomisc")
            if misc:
                return [self.paragraph(item) for item in misc]
            return [self.paragraph(node)]
        if kind in {"bridgehead"}:
            return [{"type": "discreteHeading", "id": node.get(XML_ID), "title": plain_text(node), "level": level, "location": loc()}]
        if kind in {"hr"}:
            return [{"type": "thematicBreak", "location": loc()}]

        # Transparent containers keep content rather than silently dropping it.
        converted: list[dict[str, Any]] = []
        for nested in list(node):
            if tag(nested) not in {"title", "info"}:
                converted.extend(self.blocks_for(nested, level))
        return converted

    def request(self, template_id: str, publication: dict[str, Any]) -> dict[str, Any]:
        info = child(self.root, "info")
        title = plain_text(child(info, "title")) if info is not None else "Untitled"
        subtitle = plain_text(child(info, "subtitle")) if info is not None else ""
        authors = []
        if info is not None:
            for author in children(info, "author"):
                name = plain_text(child(author, "personname")) or plain_text(author)
                if name:
                    authors.append(re.sub(r"\s+", " ", name))
        language = self.root.get("{http://www.w3.org/XML/1998/namespace}lang", "ko")
        blocks: list[dict[str, Any]] = []
        for node in list(self.root):
            if tag(node) != "info":
                blocks.extend(self.blocks_for(node, 1))
        return {
            "document": {
                "version": 4,
                "metadata": {"title": title, "author": ", ".join(authors), "language": language},
                "blocks": blocks,
                "diagnostics": [],
            },
            "bibliography": [],
            "assets": self.assets,
            "cover": {"title": title, "subtitle": subtitle, "author": ", ".join(authors)},
            "publication": publication,
            "templateId": template_id,
        }


def convert_docbook(xml_path: Path, book_dir: Path, template_id: str, publication: dict[str, Any]) -> dict[str, Any]:
    root = ET.parse(xml_path).getroot()
    return Converter(root, book_dir).request(template_id, publication)
