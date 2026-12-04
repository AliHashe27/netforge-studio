"""
Build NetForge Studio Complete Project Documentation PDF.

Reads README.md and docs/*.md in order, converts Markdown to styled HTML,
adds a Cover Page and Table of Contents, and compiles to:
    docs/NetForge_Studio_Documentation.pdf
"""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path
import markdown
from xhtml2pdf import pisa


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_PDF = BASE_DIR / "docs" / "NetForge_Studio_Documentation.pdf"

DOC_SECTIONS = [
    ("1. Project Overview & Quickstart", BASE_DIR / "README.md"),
    ("2. System Architecture & Export Engines", BASE_DIR / "docs" / "ARCHITECTURE_AND_EXPORT.md"),
    ("3. REST API & AI Architect Reference", BASE_DIR / "docs" / "API_AND_AI_ARCHITECT.md"),
    ("4. Frontend Workbench & Canvas Engine", BASE_DIR / "docs" / "FRONTEND_WORKBENCH.md"),
]


_PDF_GLYPH_MAP = str.maketrans({
    "├": "|",
    "└": "+",
    "│": "|",
    "─": "-",
    "→": "->",
    "←": "<-",
    "↔": "<->",
    "⇒": "=>",
    "≥": ">=",
    "≤": "<=",
    "×": "x",
    "–": "-",
    "—": "--",
})


def _strip_non_bmp(text: str) -> str:
    """Normalize box-drawing/arrow glyphs and remove non-BMP characters for PDF fonts."""
    text = text.translate(_PDF_GLYPH_MAP)
    return "".join(ch for ch in text if ord(ch) <= 0xFFFF)


def _preprocess_markdown(md_text: str) -> str:
    """Convert mermaid blocks into styled HTML boxes and clean non-BMP characters."""
    cleaned = _strip_non_bmp(md_text)

    def _mermaid_repl(match: re.Match[str]) -> str:
        diagram_src = html.escape(match.group(1).strip())
        return (
            '\n<div class="mermaid-box">'
            '<div class="mermaid-title">System Architecture Diagram (Mermaid)</div>'
            f'<pre class="mermaid-pre">{diagram_src}</pre>'
            "</div>\n"
        )

    return re.sub(r"```mermaid\s*\n(.*?)```", _mermaid_repl, cleaned, flags=re.DOTALL)


def build_html_document() -> str:
    """Assemble the full HTML document with cover page, TOC, and all documentation sections."""
    today_str = date.today().isoformat()
    md = markdown.Markdown(extensions=["tables", "fenced_code", "toc"])

    toc_items = []
    section_blocks = []

    for idx, (section_title, file_path) in enumerate(DOC_SECTIONS, start=1):
        if not file_path.exists():
            raise FileNotFoundError(f"Required documentation file missing: {file_path}")
        raw_md = file_path.read_text(encoding="utf-8")
        processed_md = _preprocess_markdown(raw_md)
        md.reset()
        body_html = md.convert(processed_md)

        anchor = f"section-{idx}"
        rel_path = file_path.relative_to(BASE_DIR).as_posix()
        toc_items.append(
            f'<li><a href="#{anchor}">{html.escape(section_title)}</a> '
            f'<span class="toc-path">({html.escape(rel_path)})</span></li>'
        )
        section_blocks.append(
            f'<div class="doc-section" id="{anchor}">'
            f'<div class="section-banner">{html.escape(section_title)} '
            f'<span class="section-file">{html.escape(rel_path)}</span></div>'
            f"{body_html}"
            "</div>"
        )

    css = """
    @page {
        size: a4;
        margin: 18mm 15mm 20mm 15mm;
        @frame footer_frame {
            -pdf-frame-content: footer_content;
            left: 15mm;
            right: 15mm;
            bottom: 6mm;
            height: 10mm;
        }
    }
    @page cover_page {
        size: a4;
        margin: 22mm 20mm 22mm 20mm;
    }
    body {
        font-family: Helvetica, Arial, sans-serif;
        font-size: 9.5pt;
        line-height: 1.45;
        color: #1e293b;
    }
    #footer_content {
        font-size: 8pt;
        color: #64748b;
        border-top: 0.5pt solid #cbd5e1;
        padding-top: 3pt;
        text-align: right;
    }
    .cover {
        page: cover_page;
        page-break-after: always;
        padding-top: 40mm;
    }
    .cover-badge {
        display: inline-block;
        background-color: #0f172a;
        color: #38bdf8;
        font-size: 9pt;
        font-weight: bold;
        padding: 4pt 10pt;
        letter-spacing: 1pt;
        margin-bottom: 14pt;
    }
    .cover-title {
        font-size: 26pt;
        font-weight: bold;
        color: #0f172a;
        margin: 0 0 8pt 0;
        line-height: 1.2;
    }
    .cover-subtitle {
        font-size: 13pt;
        color: #334155;
        margin: 0 0 24pt 0;
    }
    .cover-meta {
        background-color: #f8fafc;
        border-left: 4pt solid #0284c7;
        padding: 12pt 14pt;
        margin-top: 16pt;
    }
    .cover-meta p {
        margin: 4pt 0;
        font-size: 9.5pt;
        color: #334155;
    }
    .toc-page {
        page-break-after: always;
    }
    .toc-title {
        font-size: 16pt;
        font-weight: bold;
        color: #0f172a;
        border-bottom: 1.5pt solid #0284c7;
        padding-bottom: 4pt;
        margin-bottom: 12pt;
    }
    .toc-list {
        list-style-type: none;
        padding-left: 0;
    }
    .toc-list li {
        font-size: 11pt;
        margin: 8pt 0;
        padding: 6pt 8pt;
        background-color: #f8fafc;
        border-left: 3pt solid #0f172a;
    }
    .toc-list a {
        color: #0f172a;
        text-decoration: none;
        font-weight: bold;
    }
    .toc-path {
        font-family: Courier, monospace;
        font-size: 8.5pt;
        color: #64748b;
    }
    .doc-section {
        page-break-before: always;
    }
    .doc-section:first-of-type {
        page-break-before: avoid;
    }
    .section-banner {
        background-color: #0f172a;
        color: #f8fafc;
        font-size: 10pt;
        font-weight: bold;
        padding: 5pt 8pt;
        margin-bottom: 10pt;
    }
    .section-file {
        font-family: Courier, monospace;
        font-size: 8pt;
        color: #94a3b8;
        font-weight: normal;
    }
    h1 {
        font-size: 16pt;
        color: #0f172a;
        border-bottom: 1.5pt solid #cbd5e1;
        padding-bottom: 3pt;
        margin-top: 14pt;
        margin-bottom: 8pt;
    }
    h2 {
        font-size: 13pt;
        color: #1e3a8a;
        border-bottom: 0.75pt solid #e2e8f0;
        padding-bottom: 2pt;
        margin-top: 12pt;
        margin-bottom: 6pt;
    }
    h3 {
        font-size: 10.5pt;
        color: #0f172a;
        margin-top: 9pt;
        margin-bottom: 4pt;
    }
    p, li {
        word-wrap: break-word;
    }
    a {
        color: #0284c7;
        text-decoration: underline;
    }
    blockquote {
        margin: 8pt 0;
        padding: 6pt 10pt;
        background-color: #f8fafc;
        border-left: 3pt solid #0284c7;
        color: #334155;
    }
    code {
        font-family: Courier, monospace;
        font-size: 8.2pt;
        background-color: #f1f5f9;
        color: #0f172a;
        padding: 1pt 2pt;
    }
    pre {
        font-family: Courier, monospace;
        font-size: 7.8pt;
        line-height: 1.35;
        background-color: #f1f5f9;
        border: 0.5pt solid #cbd5e1;
        padding: 6pt 8pt;
        margin: 6pt 0 10pt 0;
        white-space: pre-wrap;
        word-wrap: break-word;
    }
    pre code {
        background-color: transparent;
        padding: 0;
    }
    .mermaid-box {
        border: 0.75pt solid #94a3b8;
        background-color: #f8fafc;
        margin: 8pt 0 10pt 0;
    }
    .mermaid-title {
        background-color: #1e293b;
        color: #f8fafc;
        font-size: 8.5pt;
        font-weight: bold;
        padding: 4pt 8pt;
    }
    .mermaid-pre {
        border: none;
        margin: 0;
        background-color: #f8fafc;
    }
    table {
        width: 100%;
        border-collapse: collapse;
        table-layout: fixed;
        margin: 8pt 0 12pt 0;
        font-size: 8.2pt;
    }
    th {
        background-color: #1e293b;
        color: #ffffff;
        font-weight: bold;
        text-align: left;
        padding: 5pt 6pt;
        border: 0.5pt solid #334155;
        word-wrap: break-word;
    }
    td {
        padding: 4pt 6pt;
        border: 0.5pt solid #cbd5e1;
        vertical-align: top;
        word-wrap: break-word;
    }
    tr:nth-child(even) td {
        background-color: #f8fafc;
    }
    hr {
        border: none;
        border-top: 0.75pt solid #cbd5e1;
        margin: 10pt 0;
    }
    """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>NetForge Studio — Complete Project Documentation</title>
<style>{css}</style>
</head>
<body>
<div id="footer_content">
  NetForge Studio v1.3.0 &mdash; Complete Project Documentation &nbsp;|&nbsp; Page <pdf:pagenumber /> of <pdf:pagecount />
</div>

<div class="cover">
  <div class="cover-badge">TECHNICAL DOCUMENTATION</div>
  <div class="cover-title">NetForge Studio &mdash; Complete Project Documentation</div>
  <div class="cover-subtitle">Intelligent Cisco Network Configuration Automation, Topology Workbench &amp; Predictive Failure Detection Platform</div>
  <div class="cover-meta">
    <p><strong>Version:</strong> 1.3.0</p>
    <p><strong>Date:</strong> {html.escape(today_str)}</p>
    <p><strong>Target Platform:</strong> Cisco IOS / IOS-XE &amp; Cisco Packet Tracer 9.0+</p>
    <p><strong>Core Stack:</strong> FastAPI, SQLAlchemy, Pydantic v2, Google Gemini Vision, packet-tracer-pkt-format</p>
  </div>
</div>

<div class="toc-page">
  <div class="toc-title">Table of Contents</div>
  <ul class="toc-list">
    {''.join(toc_items)}
  </ul>
</div>

{''.join(section_blocks)}
</body>
</html>
"""


def build_pdf(output_path: Path = OUTPUT_PDF) -> Path:
    """Render the complete documentation HTML to a PDF file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    html_content = build_html_document()
    with open(output_path, "wb") as pdf_file:
        status = pisa.CreatePDF(html_content, dest=pdf_file, encoding="utf-8")
    if status.err:
        raise RuntimeError(f"xhtml2pdf reported {status.err} error(s) while generating {output_path}")
    return output_path


if __name__ == "__main__":
    pdf_path = build_pdf()
    size_kb = pdf_path.stat().st_size / 1024
    print(f"Generated PDF: {pdf_path} ({size_kb:.1f} KB)")
