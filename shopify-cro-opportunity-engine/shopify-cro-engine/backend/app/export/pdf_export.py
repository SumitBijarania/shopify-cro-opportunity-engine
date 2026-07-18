"""Renders the audit report to PDF by converting the Markdown export to
styled HTML and rendering it with WeasyPrint. Reuses markdown_export so the
Markdown and PDF outputs never drift out of sync with each other.

WeasyPrint depends on system libraries (Pango, cairo, gdk-pixbuf) that
aren't always present out of the box. The import is deferred into
render_pdf() so the rest of the API keeps working (including Markdown
export) even on a machine where those aren't installed yet - see the
README for install instructions per OS."""
from __future__ import annotations

import markdown2

from app.export.markdown_export import render_markdown
from app.models.schemas import AuditReport, CompetitorComparison, ExperimentBrief

PDF_CSS = """
@page { size: Letter; margin: 2cm; }
body { font-family: 'Helvetica Neue', Arial, sans-serif; color: #1a1a1a; line-height: 1.5; font-size: 10.5pt; }
h1 { font-size: 22pt; margin-bottom: 0.2em; color: #14213d; }
h2 { font-size: 15pt; margin-top: 1.6em; border-bottom: 2px solid #e5c07b; padding-bottom: 0.2em; color: #14213d; }
h3 { font-size: 12.5pt; margin-top: 1.4em; margin-bottom: 0.3em; color: #14213d; }
table { border-collapse: collapse; width: 100%; margin: 0.8em 0; font-size: 9.5pt; }
th, td { border: 1px solid #d8d8d8; padding: 6px 8px; text-align: left; }
th { background: #f4f1ea; }
code { background: #f4f1ea; padding: 1px 4px; border-radius: 3px; }
ul { margin-top: 0.2em; }
strong { color: #14213d; }
"""


def render_pdf(
    report: AuditReport,
    output_path: str,
    comparison: CompetitorComparison | None = None,
    experiment_briefs: list[ExperimentBrief] | None = None,
) -> str:
    try:
        from weasyprint import HTML
    except (ImportError, OSError) as exc:
        raise RuntimeError(
            "PDF export requires WeasyPrint's system libraries (Pango, cairo, gdk-pixbuf). "
            "Install them for your OS (see README) or use the Markdown export instead. "
            f"Original error: {exc}"
        ) from exc

    markdown_text = render_markdown(report, comparison, experiment_briefs)
    body_html = markdown2.markdown(markdown_text, extras=["tables", "fenced-code-blocks"])
    full_html = f"<html><head><meta charset='utf-8'><style>{PDF_CSS}</style></head><body>{body_html}</body></html>"
    HTML(string=full_html).write_pdf(output_path)
    return output_path
