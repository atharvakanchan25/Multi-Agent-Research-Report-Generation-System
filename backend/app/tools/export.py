"""
Export tool: converts a finalized report into PDF or DOCX.

PDF  — WeasyPrint renders HTML+CSS → PDF (print-quality layout, headers/footers)
DOCX — python-docx builds a structured Word document with styles and hyperlinks

Both formats include:
  - Cover page (title, date, confidence score)
  - All report sections parsed from markdown
  - Contradiction / low-confidence callout boxes
  - Numbered bibliography with source-type badges
  - Run metadata table (run_id, model, token usage, cost)
"""
from __future__ import annotations

import asyncio
import io
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

_CSS_PATH = Path(__file__).parent / "report.css"


# ── Public dataclass passed in from the API route ────────────────────────────

@dataclass
class ExportPayload:
    run_id: str
    topic: str
    report_text: str          # final markdown report
    citations: list[dict]     # list of Citation-like dicts
    contradictions: list[str]
    low_confidence_claims: list[str]
    overall_confidence: float
    created_at: datetime
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_cost_usd: float = 0.0
    model: str = "ollama/llama3.2:3b"


# ── PDF export ────────────────────────────────────────────────────────────────

async def export_pdf(payload: ExportPayload) -> bytes:
    """Render the report as a PDF. Runs WeasyPrint in a thread pool."""
    html = _build_html(payload)
    return await asyncio.get_event_loop().run_in_executor(None, _render_pdf, html)


def _render_pdf(html: str) -> bytes:
    from weasyprint import HTML, CSS
    buf = io.BytesIO()
    css = CSS(filename=str(_CSS_PATH)) if _CSS_PATH.exists() else None
    HTML(string=html).write_pdf(buf, stylesheets=[css] if css else [])
    return buf.getvalue()


def _build_html(p: ExportPayload) -> str:
    confidence_class = (
        "confidence-high" if p.overall_confidence >= 0.7
        else "confidence-med" if p.overall_confidence >= 0.4
        else "confidence-low"
    )
    confidence_label = f"{p.overall_confidence:.0%} confidence"

    body_html = _markdown_to_html(p.report_text)
    callouts_html = _build_callouts_html(p.contradictions, p.low_confidence_claims)
    references_html = _build_references_html(p.citations)
    meta_html = _build_meta_table_html(p)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{_esc(p.topic)}</title>
</head>
<body>
  <div class="cover">
    <h1>{_esc(p.topic)}</h1>
    <div class="meta">Generated {p.created_at.strftime('%B %d, %Y')}</div>
    <div class="confidence-badge {confidence_class}">{confidence_label}</div>
  </div>

  <div class="report-body">
    {body_html}
    {callouts_html}
  </div>

  <div class="references">
    <h2>References</h2>
    {references_html}
  </div>

  <div class="run-metadata">
    <h2>Run Metadata</h2>
    {meta_html}
  </div>
</body>
</html>"""


def _markdown_to_html(md: str) -> str:
    """Minimal markdown → HTML converter (headings, bold, lists, paragraphs)."""
    lines = md.split("\n")
    html_lines: list[str] = []
    in_list = False

    for line in lines:
        # headings
        if line.startswith("### "):
            if in_list: html_lines.append("</ul>"); in_list = False
            html_lines.append(f"<h3>{_inline(line[4:])}</h3>")
        elif line.startswith("## "):
            if in_list: html_lines.append("</ul>"); in_list = False
            html_lines.append(f"<h2>{_inline(line[3:])}</h2>")
        elif line.startswith("# "):
            if in_list: html_lines.append("</ul>"); in_list = False
            html_lines.append(f"<h1>{_inline(line[2:])}</h1>")
        # unordered list
        elif line.startswith("- ") or line.startswith("* "):
            if not in_list: html_lines.append("<ul>"); in_list = True
            html_lines.append(f"<li>{_inline(line[2:])}</li>")
        # blank line
        elif line.strip() == "":
            if in_list: html_lines.append("</ul>"); in_list = False
        # paragraph
        else:
            if in_list: html_lines.append("</ul>"); in_list = False
            html_lines.append(f"<p>{_inline(line)}</p>")

    if in_list:
        html_lines.append("</ul>")
    return "\n".join(html_lines)


def _inline(text: str) -> str:
    """Process inline markdown: bold, italic, citation refs [N]."""
    text = _esc(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    text = re.sub(r"\[(\d+)\]", r'<a class="citation-ref" href="#ref-\1">[\1]</a>', text)
    return text


def _build_callouts_html(contradictions: list[str], low_confidence: list[str]) -> str:
    parts = []
    if contradictions:
        items = "".join(f"<li>{_esc(c)}</li>" for c in contradictions)
        parts.append(f'<div class="callout callout-warning"><strong>⚠ Contradictions identified:</strong><ul>{items}</ul></div>')
    if low_confidence:
        items = "".join(f"<li>{_esc(c)}</li>" for c in low_confidence)
        parts.append(f'<div class="callout callout-info"><strong>ℹ Low-confidence claims:</strong><ul>{items}</ul></div>')
    return "\n".join(parts)


def _build_references_html(citations: list[dict]) -> str:
    if not citations:
        return "<p>No sources cited.</p>"
    items = []
    for i, c in enumerate(citations, 1):
        badge_class = f"badge-{c.get('source_type', 'web')}"
        badge_label = c.get("source_type", "web").replace("_", " ")
        items.append(
            f'<div class="reference-item" id="ref-{i}">'
            f'[{i}] {_esc(c.get("title", "Untitled"))}. '
            f'<a href="{_esc(c.get("url", ""))}">{_esc(c.get("url", ""))}</a>'
            f'<span class="source-badge {badge_class}">{badge_label}</span>'
            f"</div>"
        )
    return "\n".join(items)


def _build_meta_table_html(p: ExportPayload) -> str:
    rows = [
        ("Run ID", p.run_id),
        ("Model", p.model),
        ("Prompt tokens", f"{p.total_prompt_tokens:,}"),
        ("Completion tokens", f"{p.total_completion_tokens:,}"),
        ("Estimated cost", f"${p.total_cost_usd:.4f}"),
        ("Generated at", p.created_at.strftime("%Y-%m-%d %H:%M UTC")),
    ]
    trs = "".join(f"<tr><td>{k}</td><td>{_esc(str(v))}</td></tr>" for k, v in rows)
    return f'<table class="run-meta">{trs}</table>'


def _esc(text: str) -> str:
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))


# ── DOCX export ───────────────────────────────────────────────────────────────

async def export_docx(payload: ExportPayload) -> bytes:
    """Build a Word document. Runs python-docx in a thread pool."""
    return await asyncio.get_event_loop().run_in_executor(None, _render_docx, payload)


def _render_docx(p: ExportPayload) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    doc = Document()

    # ── document styles ───────────────────────────────────────────────────────
    _set_doc_margins(doc)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    # ── cover page ────────────────────────────────────────────────────────────
    title_para = doc.add_heading(p.topic, level=0)
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    meta_para = doc.add_paragraph(f"Generated {p.created_at.strftime('%B %d, %Y')}")
    meta_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_para.runs[0].font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    conf_para = doc.add_paragraph(f"Overall confidence: {p.overall_confidence:.0%}")
    conf_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    conf_para.runs[0].bold = True

    doc.add_page_break()

    # ── report body (parse markdown sections) ─────────────────────────────────
    for line in p.report_text.split("\n"):
        if line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith("# "):
            doc.add_heading(line[2:].strip(), level=1)
        elif line.startswith("- ") or line.startswith("* "):
            p_obj = doc.add_paragraph(line[2:].strip(), style="List Bullet")
            _apply_inline_formatting(p_obj)
        elif line.strip():
            p_obj = doc.add_paragraph(line.strip())
            _apply_inline_formatting(p_obj)

    # ── contradictions / low-confidence callouts ──────────────────────────────
    if p.contradictions:
        doc.add_heading("⚠ Contradictions Identified", level=2)
        for c in p.contradictions:
            doc.add_paragraph(c, style="List Bullet")

    if p.low_confidence_claims:
        doc.add_heading("ℹ Low-Confidence Claims", level=2)
        for c in p.low_confidence_claims:
            doc.add_paragraph(c, style="List Bullet")

    # ── references ────────────────────────────────────────────────────────────
    doc.add_page_break()
    doc.add_heading("References", level=1)
    for i, c in enumerate(p.citations, 1):
        ref_para = doc.add_paragraph(style="Normal")
        ref_para.paragraph_format.left_indent = Pt(24)
        ref_para.paragraph_format.first_line_indent = Pt(-24)
        run = ref_para.add_run(f"[{i}] {c.get('title', 'Untitled')}. ")
        _add_hyperlink(ref_para, c.get("url", ""), c.get("url", ""))
        ref_para.add_run(f"  [{c.get('source_type', 'web')}]").font.color.rgb = RGBColor(0x66, 0x66, 0x99)

    # ── run metadata ──────────────────────────────────────────────────────────
    doc.add_page_break()
    doc.add_heading("Run Metadata", level=1)
    table = doc.add_table(rows=6, cols=2)
    table.style = "Table Grid"
    rows_data = [
        ("Run ID", p.run_id),
        ("Model", p.model),
        ("Prompt tokens", str(p.total_prompt_tokens)),
        ("Completion tokens", str(p.total_completion_tokens)),
        ("Estimated cost", f"${p.total_cost_usd:.4f}"),
        ("Generated at", p.created_at.strftime("%Y-%m-%d %H:%M UTC")),
    ]
    for i, (k, v) in enumerate(rows_data):
        table.rows[i].cells[0].text = k
        table.rows[i].cells[0].paragraphs[0].runs[0].bold = True
        table.rows[i].cells[1].text = v

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _apply_inline_formatting(para) -> None:
    """Bold **text** in an existing paragraph's runs."""
    from docx.shared import Pt
    full_text = para.text
    if "**" not in full_text:
        return
    para.clear()
    parts = re.split(r"(\*\*.*?\*\*)", full_text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            run = para.add_run(part[2:-2])
            run.bold = True
        else:
            para.add_run(part)


def _add_hyperlink(para, url: str, text: str) -> None:
    """Insert a clickable hyperlink into a paragraph."""
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    part = para.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rStyle = OxmlElement("w:rStyle")
    rStyle.set(qn("w:val"), "Hyperlink")
    rPr.append(rStyle)
    new_run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    para._p.append(hyperlink)


def _set_doc_margins(doc) -> None:
    from docx.shared import Cm
    from docx.oxml.ns import qn
    section = doc.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.0)
