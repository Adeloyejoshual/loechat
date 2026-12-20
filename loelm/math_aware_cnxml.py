"""Build a review-only, math-aware text draft from pinned OpenStax CNXML.

This module is deliberately separate from the approved-corpus preparation and
training paths. It verifies source hashes, preserves mathematical structure and
usable tables, emits an exclusion/provenance report, and always marks outputs as
not training-ready. It does not make rights decisions or alter validators.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

SKIP_ASSET_TAGS = {"figure", "media", "image", "subfigure", "audio", "video", "object"}
TABLE_RISK_TAGS = SKIP_ASSET_TAGS | {"caption", "footnote", "citation", "cite"}
TABLE_RISK_RE = re.compile(r"\b(?:credit|copyright|courtesy of|source\s*:|licensed under)\b|https?://", re.I)
CC_BY_URL = "https://creativecommons.org/licenses/by/4.0/"


def local_name(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _children_text(element: ET.Element, skip: set[str] | None = None) -> str:
    skip = skip or set()
    pieces = [element.text or ""]
    for child in list(element):
        if local_name(child) not in skip:
            pieces.append(_children_text(child, skip))
        pieces.append(child.tail or "")
    return "".join(pieces)


def mathml_to_text(node: ET.Element) -> str:
    """Render the MathML structures used by the pinned modules to readable text."""
    tag = local_name(node)
    children = [mathml_to_text(child) for child in list(node)]
    if tag in {"math", "mrow", "mstyle", "semantics", "mphantom"}:
        return "".join(children)
    if tag in {"mi", "mn", "mo", "mtext", "ms"}:
        return clean_space("".join(node.itertext()))
    if tag == "mspace":
        return " "
    if tag == "msup" and len(children) >= 2:
        return f"{_math_group(children[0])}^{{{children[1]}}}"
    if tag == "msub" and len(children) >= 2:
        return f"{_math_group(children[0])}_{{{children[1]}}}"
    if tag == "msubsup" and len(children) >= 3:
        return f"{_math_group(children[0])}_{{{children[1]}}}^{{{children[2]}}}"
    if tag == "mfrac" and len(children) >= 2:
        return f"\\frac{{{children[0]}}}{{{children[1]}}}"
    if tag == "msqrt":
        return f"\\sqrt{{{''.join(children)}}}"
    if tag == "mroot" and len(children) >= 2:
        return f"\\sqrt[{children[1]}]{{{children[0]}}}"
    if tag == "mmultiscripts":
        return _render_multiscripts(node)
    if tag in {"mprescripts", "none"}:
        return ""
    if tag == "mtable":
        rows = [mathml_to_text(row) for row in list(node)]
        return " \\\\ ".join(rows)
    if tag == "mtr":
        return " & ".join(children)
    if tag == "mtd":
        return "".join(children)
    if tag in {"mover", "munder", "munderover"}:
        # No such construct appears in the current pinned set. Preserve content
        # visibly rather than silently drop it, and identify it in the report.
        return " ; ".join(children)
    if tag in {"menclose", "mpadded", "merror", "maction", "mrow"}:
        return "".join(children)
    # Fall back to textual descendants. The report records any unknown math tag.
    return clean_space("".join(node.itertext()))


def _math_group(value: str) -> str:
    value = value.strip()
    if not value:
        return "{}"
    if len(value) == 1 or value.startswith("\\"):
        return value
    return f"\\left({value}\\right)"


def _render_multiscripts(node: ET.Element) -> str:
    """Render MathML <mmultiscripts> without guessing its script position."""
    children = list(node)
    if not children:
        return ""
    base = mathml_to_text(children[0])
    post: list[tuple[str, str]] = []
    pre: list[tuple[str, str]] = []
    target = post
    i = 1
    while i < len(children):
        child = children[i]
        if local_name(child) == "mprescripts":
            target = pre
            i += 1
            continue
        sub = mathml_to_text(child) if local_name(child) != "none" else ""
        sup = mathml_to_text(children[i + 1]) if i + 1 < len(children) and local_name(children[i + 1]) != "mprescripts" else ""
        if i + 1 < len(children) and local_name(children[i + 1]) != "mprescripts":
            i += 1
        target.append((sub, sup))
        i += 1
    rendered = base
    for sub, sup in post:
        if sub:
            rendered += f"_{{{sub}}}"
        if sup:
            rendered += f"^{{{sup}}}"
    for sub, sup in reversed(pre):
        rendered = f"\\prescript{{{sup}}}{{{sub}}}{{{rendered}}}"
    return rendered


def _escape_table_cell(value: str) -> str:
    return clean_space(value).replace("|", "\\|")


class CNXMLExtractor:
    def __init__(self, raw: bytes, title: str, document_id: str,
                 source_url: str, revision: str) -> None:
        self.root = ET.fromstring(raw)
        self.title = title
        self.document_id = document_id
        self.source_url = source_url
        self.revision = revision
        self.source_sha256 = sha256(raw)
        self.report: dict[str, Any] = {
            "document_id": document_id,
            "title": title,
            "source_url": source_url,
            "source_revision": revision,
            "source_sha256": self.source_sha256,
            "output_sha256": "",
            "review_only": True,
            "training_ready": False,
            "rights_review_status": "pending-human-review",
            "sections": 0,
            "examples": 0,
            "exercises": 0,
            "equation_nodes": 0,
            "equations_rendered": 0,
            "tables_seen": 0,
            "tables_rendered": 0,
            "tables_excluded_for_third_party_indicators": [],
            "excluded_assets": [],
            "footnotes_for_review": [],
            "external_links": [],
            "unknown_mathml_tags": [],
            "unknown_cnxml_tags": [],
            "warnings": [],
        }
        self._id_index = {e.get("id"): e for e in self.root.iter() if e.get("id")}
        self._parent = {child: parent for parent in self.root.iter() for child in list(parent)}
        self._caption_or_credit = self._collect_asset_details()
        self.report["visual_asset_inventory"] = list(self._caption_or_credit.values())
        self._rendered_equations: set[int] = set()
        self._rendered_tables: set[int] = set()
        self._excluded_table_equations: set[int] = set()
        self._source_equations = [e for e in self.root.iter() if local_name(e) == "equation"]
        self._source_tables = [e for e in self.root.iter() if local_name(e) == "table"]
        self.report["equation_nodes"] = len(self._source_equations)
        self.report["tables_seen"] = len(self._source_tables)
        self.report["tables_nested_in_excluded_visuals"] = [
            e.get("id", "unlabelled") for e in self._source_tables if self._has_ancestor(e, SKIP_ASSET_TAGS)
        ]
        self.report["equations_nested_in_excluded_visuals"] = sum(
            1 for e in self._source_equations if self._has_ancestor(e, SKIP_ASSET_TAGS | {"footnote"})
        )
        self.report["equation_duplicate_render_attempts"] = 0
        self.report["table_duplicate_render_attempts"] = 0

    def _collect_asset_details(self) -> dict[str, dict[str, Any]]:
        details: dict[str, dict[str, Any]] = {}
        for element in self.root.iter():
            name = local_name(element)
            if name not in SKIP_ASSET_TAGS:
                continue
            ident = element.get("id") or ""
            record = details.setdefault(ident or f"asset-{len(details)+1}", {
                "element": name, "id": ident, "alt": "", "caption_or_credit": "",
                "source_references": [],
            })
            if name in {"media", "image"}:
                record["alt"] = element.get("alt", "")
                record["source_references"].append(element.get("src", ""))
            if name == "figure":
                record["caption_or_credit"] = clean_space(_children_text(element))
        return details

    def _has_ancestor(self, node: ET.Element, tags: set[str]) -> bool:
        parent = self._parent.get(node)
        while parent is not None:
            if local_name(parent) in tags:
                return True
            parent = self._parent.get(parent)
        return False

    def _math_tags(self, node: ET.Element) -> None:
        supported = {
            "math", "mrow", "mi", "mn", "mo", "mtext", "ms", "mspace", "msup",
            "msub", "msubsup", "mfrac", "msqrt", "mroot", "mtable", "mtr", "mtd",
            "mstyle", "semantics", "mphantom", "mover", "munder", "munderover",
            "mmultiscripts", "mprescripts", "none", "menclose", "mpadded", "merror", "maction",
        }
        for element in node.iter():
            name = local_name(element)
            if name.startswith("m") and name not in supported:
                if name not in self.report["unknown_mathml_tags"]:
                    self.report["unknown_mathml_tags"].append(name)

    def _inline(self, node: ET.Element) -> str:
        name = local_name(node)
        if name == "math":
            self._math_tags(node)
            return "\\(" + mathml_to_text(node) + "\\)"
        if name in SKIP_ASSET_TAGS:
            ident = node.get("id", "")
            self.report["excluded_assets"].append({"element": name, "id": ident,
                "alt": node.get("alt", ""), "caption_or_credit": self._caption_or_credit.get(ident, {}).get("caption_or_credit", "")})
            return f"[OMITTED {name.upper()} {ident or '(unlabelled)'}: rights not cleared]"
        if name == "footnote":
            self.report["footnotes_for_review"].append({
                "id": node.get("id", ""), "text": clean_space(_children_text(node)),
                "status": "not copied into text draft; source/reference needs human disposition",
            })
            return f"[SOURCE NOTE OMITTED {node.get('id', '')}]"
        if name == "link":
            label = clean_space(_children_text(node, SKIP_ASSET_TAGS | {"footnote"}))
            url = node.get("url", "")
            target = node.get("target-id", "")
            document = node.get("document", "")
            if url:
                self.report["external_links"].append({"label": label, "url": url})
                return f"{label} <{url}>" if label else f"[External reference: {url}]"
            if target:
                target_element = self._id_index.get(target)
                target_type = local_name(target_element) if target_element is not None else "unknown"
                if target_type in {"figure", "media", "image"}:
                    self.report["excluded_assets"].append({"element": "link-target-" + target_type,
                        "id": target, "status": "referenced visual omitted"})
                    return f"[VISUAL OMITTED {target}: rights not cleared]"
                if target_type == "table":
                    return label or f"[Table {target} follows]"
                if label:
                    return label
                return f"[Reference {target}]"
            if document:
                return label or f"[OpenStax document {document}]"
            return label
        if name == "equation":
            node_key = id(node)
            if node_key in self._rendered_equations:
                self.report["equation_duplicate_render_attempts"] += 1
                return ""
            self._rendered_equations.add(node_key)
            math_nodes = [child for child in node.iter() if local_name(child) == "math"]
            if not math_nodes:
                raw_text = clean_space(_children_text(node, SKIP_ASSET_TAGS | {"footnote"}))
                self.report["warnings"].append(f"{self.document_id}: equation without MathML: {node.get('id','')}")
                return f"\n\n[EQUATION TEXT: {raw_text}]\n\n"
            self.report["equations_rendered"] += 1
            return "\n\n$$\n" + " \\; ".join(mathml_to_text(math) for math in math_nodes) + "\n$$\n\n"
        if name == "table":
            return "\n\n" + self._table(node) + "\n\n"
        if name == "title":
            return clean_space(_children_text(node, SKIP_ASSET_TAGS | {"footnote"}))
        if name == "para":
            return clean_space(self._render_children_inline(node))
        if name in {"section", "example", "exercise", "definition", "meaning", "list", "item", "note", "commentary"}:
            return "\n" + self._block(node) + "\n"
        if name in {"content", "document", "metadata", "abstract", "label", "emphasis", "sub", "sup", "foreign", "span", "term"}:
            return self._render_children_inline(node)
        if name in {"image", "media"}:
            return ""
        if name in {"quote", "blockquote", "cite"}:
            # Preserve authored quote text in the review output but flag it for
            # rights scrutiny; do not silently treat it as cleared content.
            txt = clean_space(self._render_children_inline(node))
            self.report["warnings"].append(f"{self.document_id}: quoted/cited text requires source-rights review")
            return f"[QUOTED/CITED TEXT: {txt}]"
        children_text = self._render_children_inline(node)
        if children_text.strip() and name not in {"row", "entry", "tgroup", "tbody", "thead"}:
            self.report["unknown_cnxml_tags"].append(name)
        return children_text

    def _render_children_inline(self, node: ET.Element) -> str:
        pieces = [node.text or ""]
        for child in list(node):
            pieces.append(self._inline(child))
            pieces.append(child.tail or "")
        return "".join(pieces)

    def _table(self, table: ET.Element) -> str:
        node_key = id(table)
        if node_key in self._rendered_tables:
            self.report["table_duplicate_render_attempts"] += 1
            return ""
        self._rendered_tables.add(node_key)
        ident = table.get("id", "unlabelled")
        title_node = next((e for e in table.iter() if local_name(e) == "title"), None)
        title = clean_space(_children_text(title_node)) if title_node is not None else ""
        risk_reasons: list[str] = []
        for element in table.iter():
            name = local_name(element)
            if name in TABLE_RISK_TAGS:
                risk_reasons.append(f"contains {name} element")
            attrs = " ".join(element.attrib.values())
            if TABLE_RISK_RE.search(attrs):
                risk_reasons.append("contains source/credit/URL metadata")
            text = clean_space(element.text or "")
            if TABLE_RISK_RE.search(text):
                risk_reasons.append("contains source/credit/URL text")
        if risk_reasons:
            unique = sorted(set(risk_reasons))
            self.report["tables_excluded_for_third_party_indicators"].append({"id": ident,
                "title": title, "reasons": unique})
            for element in table.iter():
                if local_name(element) == "equation":
                    self._excluded_table_equations.add(id(element))
            return f"[TABLE OMITTED {ident}: third-party/source indicator requires review]"
        rows = []
        for row in (e for e in table.iter() if local_name(e) == "row"):
            cells = []
            for cell in (e for e in list(row) if local_name(e) == "entry"):
                cells.append(_escape_table_cell(self._render_children_inline(cell)))
            if cells:
                rows.append(" | ".join(cells))
        summary = clean_space(table.get("summary", ""))
        if not rows:
            self.report["tables_excluded_for_third_party_indicators"].append({
                "id": ident, "title": title, "reasons": ["no usable rows"]})
            return f"[TABLE OMITTED {ident}: no usable rows]"
        self.report["tables_rendered"] += 1
        label = f"Table {ident}" + (f": {title}" if title else "")
        parts = [label]
        if summary and summary not in {"..", "."}:
            parts.append("Summary: " + summary)
        parts.extend(f"Row {i}: {row}" for i, row in enumerate(rows, 1))
        return "\n".join(parts)

    def _render_work_part(self, node: ET.Element, heading: str = "") -> str:
        chunks = [heading] if heading else []
        for child in list(node):
            if local_name(child) == "title":
                continue
            rendered = self._block(child, 4)
            if rendered.strip():
                chunks.append(rendered)
        return "\n\n".join(chunks)

    def _work_item(self, node: ET.Element, kind: str, section_level: int) -> str:
        if kind == "example":
            self.report["examples"] += 1
        else:
            self.report["exercises"] += 1
        direct_title = next((clean_space(_children_text(c, SKIP_ASSET_TAGS | {"footnote"}))
                             for c in list(node) if local_name(c) == "title"), "")
        nested_exercise = next((c for c in list(node) if local_name(c) == "exercise"), None) if kind == "example" else None
        if nested_exercise is not None:
            self.report["exercises"] += 1
        work = nested_exercise if nested_exercise is not None else node
        problem = next((c for c in list(work) if local_name(c) == "problem"), None)
        solution = next((c for c in list(work) if local_name(c) == "solution"), None)
        problem_title = next((clean_space(_children_text(e, SKIP_ASSET_TAGS | {"footnote"}))
                              for e in problem.iter() if local_name(e) == "title"), "") if problem is not None else ""
        title = direct_title or problem_title
        prefix = "Worked example" if kind == "example" else "Exercise"
        heading = f"### {prefix}: {title}" if title else f"### {prefix}"
        chunks = [heading]
        if problem is not None:
            chunks.append(self._render_work_part(problem))
        if solution is not None:
            chunks.append(self._render_work_part(solution, "#### Solution"))
        if problem is None and solution is None:
            for child in list(work):
                if local_name(child) != "title":
                    rendered = self._block(child, section_level)
                    if rendered.strip():
                        chunks.append(rendered)
        else:
            for child in list(work):
                if child in {problem, solution} or local_name(child) == "title":
                    continue
                rendered = self._block(child, section_level)
                if rendered.strip():
                    chunks.append(rendered)
        extra_parent = node if nested_exercise is not None else None
        if extra_parent is not None:
            for child in list(extra_parent):
                if child is nested_exercise or local_name(child) == "title":
                    continue
                rendered = self._block(child, section_level)
                if rendered.strip():
                    chunks.append(rendered)
        return "\n\n".join(x for x in chunks if x.strip())

    def _block(self, node: ET.Element, section_level: int = 2) -> str:
        name = local_name(node)
        if name == "section":
            self.report["sections"] += 1
            chunks = []
            for child in list(node):
                if local_name(child) == "title":
                    title = clean_space(_children_text(child, SKIP_ASSET_TAGS | {"footnote"}))
                    if title:
                        chunks.append("#" * min(section_level, 6) + " " + title)
                else:
                    chunks.append(self._block(child, section_level + 1))
            return "\n\n".join(x for x in chunks if x.strip())
        if name in {"example", "exercise"}:
            return self._work_item(node, name, section_level)
        if name == "equation":
            return self._inline(node)
        if name == "table":
            return self._table(node)
        if name == "informaltable":
            return self._table(node)
        if name in SKIP_ASSET_TAGS:
            return self._inline(node)
        if name == "footnote":
            return self._inline(node)
        if name == "title":
            return ""
        if name == "para":
            return clean_space(self._render_children_inline(node))
        if name in {"equation", "table"}:
            return self._inline(node)
        if name == "note":
            title = next((clean_space(_children_text(c, SKIP_ASSET_TAGS | {"footnote"})) for c in list(node) if local_name(c) == "title"), "")
            label = next((clean_space(_children_text(c, SKIP_ASSET_TAGS | {"footnote"})) for c in list(node) if local_name(c) == "label"), "")
            heading = title or label.removesuffix(" label")
            body = [self._block(c, section_level) for c in list(node) if local_name(c) not in {"title", "label"}]
            return "\\n\\n".join([("#### " + heading) if heading else ""] + [x for x in body if x.strip()]).strip()
        if name in {"span", "term", "emphasis", "label", "sub", "sup", "foreign"}:
            return self._render_children_inline(node)
        if name == "list":
            items = [self._block(c, section_level) for c in list(node) if local_name(c) == "item"]
            return "\n".join("- " + x.replace("\n", " ") for x in items if x.strip())
        if name == "item":
            return clean_space(self._render_children_inline(node))
        if name == "definition":
            return "### Definition\n\n" + "\n\n".join(self._block(c, section_level) for c in list(node) if local_name(c) != "title")
        if name == "commentary":
            parts = [self._block(c, section_level) for c in list(node)]
            return "\n\n".join(part for part in parts if part.strip())
        if name == "note":
            title = next((clean_space(_children_text(c, SKIP_ASSET_TAGS | {"footnote"}))
                          for c in list(node) if local_name(c) == "title"), "")
            label = next((clean_space(_children_text(c, SKIP_ASSET_TAGS | {"footnote"}))
                          for c in list(node) if local_name(c) == "label"), "")
            heading = title or label.removesuffix(" label")
            body = [self._block(c, section_level) for c in list(node)
                    if local_name(c) not in {"title", "label"}]
            prefix = "#### " + heading if heading else ""
            return "\n\n".join([prefix] + [x for x in body if x.strip()]).strip()
        children = [self._block(child, section_level) for child in list(node)]
        if children:
            direct_title = next((clean_space(_children_text(c, SKIP_ASSET_TAGS | {"footnote"}))
                                 for c in list(node) if local_name(c) == "title"), "")
            body = [self._block(c, section_level) for c in list(node) if local_name(c) != "title"]
            if direct_title:
                return "\n\n".join(["#### " + direct_title] + [x for x in body if x.strip()])
            return "\n\n".join(x for x in body if x.strip())
        txt = clean_space(self._render_children_inline(node))
        if txt:
            self.report["unknown_cnxml_tags"].append(name)
        return txt

    def extract(self) -> tuple[str, dict[str, Any]]:
        content = next((e for e in self.root.iter() if local_name(e) == "content"), None)
        if content is None:
            raise ValueError(f"{self.document_id}: CNXML document has no content element")
        sections = list(content)
        lines = [
            f"# {self.title}",
            "",
            f"Source: OpenStax, Precalculus 2e, module {self.document_id}.",
            f"Pinned source: {self.source_url} (revision {self.revision}; SHA-256 {self.source_sha256}).",
            f"Source collection declares CC BY 4.0: {CC_BY_URL}",
            "Changes: mathematical/table text extraction; figures and uncleared visual assets excluded or marked; footnotes kept only in the review report.",
            "Review-only draft. Rights and content approval are pending; not for training.",
            "",
        ]
        for child in list(content):
            if local_name(child) == "section":
                rendered = self._block(child, 2)
            elif local_name(child) in {"title", "metadata"}:
                continue
            else:
                rendered = self._block(child, 2)
            if rendered.strip():
                lines.extend([rendered, ""])
        text = "\n".join(lines).rstrip() + "\n"
        visual_equation_ids = {id(e) for e in self._source_equations if self._has_ancestor(e, SKIP_ASSET_TAGS | {"footnote"})}
        excluded_table_ids = self._excluded_table_equations & {id(e) for e in self._source_equations}
        rendered_equation_ids = self._rendered_equations - visual_equation_ids
        unaccounted_equations = {id(e) for e in self._source_equations} - visual_equation_ids - excluded_table_ids - rendered_equation_ids
        self.report["equations_rendered"] = len(rendered_equation_ids)
        self.report["equations_excluded_in_visuals_or_footnotes"] = len(visual_equation_ids)
        self.report["equations_excluded_with_unresolved_tables"] = len(excluded_table_ids)
        self.report["equations_unaccounted"] = len(unaccounted_equations)
        visual_table_ids = {id(e) for e in self._source_tables if self._has_ancestor(e, SKIP_ASSET_TAGS)}
        screened_table_ids = {id(e) for e in self._source_tables if e.get("id") in {
            item["id"] for item in self.report["tables_excluded_for_third_party_indicators"]}}
        rendered_table_ids = self._rendered_tables - visual_table_ids
        self.report["tables_excluded_with_visuals"] = self.report["tables_nested_in_excluded_visuals"]
        self.report["tables_unaccounted"] = len({id(e) for e in self._source_tables} - visual_table_ids - screened_table_ids - rendered_table_ids)
        if self.report["equations_unaccounted"]:
            self.report["warnings"].append("Some source equations were not rendered or explicitly excluded.")
        if self.report["tables_unaccounted"]:
            self.report["warnings"].append("Some source tables were not rendered or explicitly excluded.")
        if self.report["unknown_mathml_tags"]:
            self.report["warnings"].append("Unrecognized MathML tags were encountered; inspect before use.")
        if self.report["unknown_cnxml_tags"]:
            self.report["unknown_cnxml_tags"] = sorted(set(self.report["unknown_cnxml_tags"]))
            self.report["warnings"].append("Unrecognized CNXML tags with text were encountered; inspect before use.")
        if self.report["tables_excluded_for_third_party_indicators"]:
            self.report["warnings"].append("One or more tables were excluded due to source/third-party indicators.")
        self.report["output_sha256"] = sha256(text.encode("utf-8"))
        self.report["rights_review_status"] = "pending-human-review"
        self.report["training_ready"] = False
        return text, self.report


def build_review_corpus(queue_path: Path, source_dir: Path, output_dir: Path) -> dict[str, Any]:
    """Create review-only text and diagnostics from already-pinned local CNXML."""
    with queue_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 12:
        raise ValueError(f"Expected 12 pinned OpenStax queue rows; found {len(rows)}")
    output_dir = output_dir.expanduser()
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing review corpus: {output_dir}")
    documents = []
    output_dir.mkdir(parents=True)
    try:
        for row in rows:
            source_path = source_dir / f"{row['document_id']}.cnxml"
            raw = source_path.read_bytes()
            source_hash = sha256(raw)
            if source_hash != row["record_sha256"].lower():
                raise ValueError(f"{row['document_id']}: pinned source hash mismatch")
            extractor = CNXMLExtractor(raw, row["title"], row["document_id"],
                                       row["source_url"], row["source_revision"])
            text, report = extractor.extract()
            report["candidate_review_decision"] = row.get("candidate_review_decision", "")
            report["candidate_review_content_match"] = row.get("candidate_review_content_match", "")
            file_name = f"openstax-{row['document_id']}-math-aware-review.txt"
            (output_dir / file_name).write_text(text, encoding="utf-8")
            report["file_name"] = file_name
            report["candidate_reviewed_by"] = row.get("candidate_reviewed_by", "")
            report["candidate_review_date_as_submitted"] = row.get("candidate_review_date_as_submitted", "")
            documents.append(report)
        manifest = {
            "schema_version": 1,
            "kind": "review-only-math-aware-extraction",
            "source_revision": rows[0]["source_revision"],
            "rights_review_status": "pending-human-review",
            "training_ready": False,
            "source_attribution": "OpenStax, Precalculus 2e; CC BY 4.0 is declared by the pinned collection/repository; verify scope and preserve attribution.",
            "documents": documents,
            "warnings": [
                "This is not the active candidate manifest and cannot be passed to training.",
                "Extraction preserves MathML and tables but does not determine third-party rights or content completeness.",
                "Review every excluded asset, footnote, table screening result, and review-to-source mapping.",
            ],
        }
        (output_dir / "review_manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return manifest
    except Exception:
        import shutil
        shutil.rmtree(output_dir, ignore_errors=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=Path("loelm/source_review_queues/openstax_precalculus_review.csv"))
    parser.add_argument("--source-dir", type=Path, default=Path("loelm/data/review/openstax_precalculus_pinned"))
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/data/review/openstax_math_aware_draft"))
    args = parser.parse_args()
    try:
        result = build_review_corpus(args.queue, args.source_dir, args.output_dir)
    except (OSError, UnicodeError, ET.ParseError, ValueError, FileExistsError) as error:
        raise SystemExit(f"Math-aware review extraction failed: {error}") from error
    print(json.dumps({"output_dir": str(args.output_dir), "documents": len(result["documents"]),
                      "training_ready": result["training_ready"], "rights_review_status": result["rights_review_status"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
