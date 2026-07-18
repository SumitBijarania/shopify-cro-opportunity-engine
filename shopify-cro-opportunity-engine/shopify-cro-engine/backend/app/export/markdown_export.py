"""Renders an AuditReport (plus optional comparison / experiment briefs) as
a clean Markdown document."""
from __future__ import annotations

import datetime as dt

from app.models.schemas import AuditReport, CompetitorComparison, ExperimentBrief

CATEGORY_LABELS = {
    "homepage": "Homepage",
    "catalog": "Catalog",
    "collections": "Collections",
    "pdp": "Product Pages",
    "cart": "Cart & Checkout",
    "merchandising": "Merchandising",
}


def _fmt_pct(value: float | None) -> str:
    return f"{value:.0f}%" if value is not None else "n/a"


def render_markdown(
    report: AuditReport,
    comparison: CompetitorComparison | None = None,
    experiment_briefs: list[ExperimentBrief] | None = None,
) -> str:
    lines: list[str] = []
    generated = dt.datetime.fromtimestamp(report.generated_at).strftime("%B %d, %Y")

    lines.append(f"# CRO Opportunity Audit: {report.brand_domain}")
    lines.append(f"_Generated {generated}_\n")
    lines.append(f"## Overall CRO Score: {report.overall_cro_score:.0f} / 100\n")

    lines.append("| Category | Score | Checks passed |")
    lines.append("|---|---|---|")
    for cs in report.category_scores:
        label = CATEGORY_LABELS.get(cs.category, cs.category)
        checks = f"{cs.checks_passed}/{cs.checks_total}" if cs.checks_total else "n/a"
        lines.append(f"| {label} | {cs.score:.0f} | {checks} |")
    lines.append("")

    crawl = report.crawl_summary
    lines.append("## Crawl Summary")
    lines.append(f"- Products sampled: {crawl.get('products_sampled', 0)}")
    lines.append(f"- Collections sampled: {crawl.get('collections_sampled', 0)}")
    lines.append(f"- Product pages sampled: {crawl.get('pdp_pages_sampled', 0)}")
    if crawl.get("crawl_warnings"):
        lines.append("- Warnings:")
        for w in crawl["crawl_warnings"]:
            lines.append(f"  - {w}")
    lines.append("")

    lines.append("## Prioritized Opportunities\n")
    lines.append("Ranked by priority score = (Impact × Confidence) / Effort, normalized 0-100.\n")

    for rank, opp in enumerate(report.opportunities, start=1):
        lines.append(f"### {rank}. {opp.title}")
        lines.append(
            f"**Category:** {CATEGORY_LABELS.get(opp.category, opp.category)} &nbsp;|&nbsp; "
            f"**Priority score:** {opp.priority_score:.0f}/100 &nbsp;|&nbsp; "
            f"**Impact:** {opp.impact}/10 &nbsp;|&nbsp; **Confidence:** {opp.confidence}/10 &nbsp;|&nbsp; "
            f"**Effort:** {opp.effort}/10"
        )
        lines.append(f"\n**Problem:** {opp.problem}\n")
        if opp.evidence:
            lines.append("**Evidence:**")
            for e in opp.evidence:
                lines.append(f"- {e}")
        lines.append(f"\n**Recommendation:** {opp.recommendation}\n")
        if opp.affected_urls:
            lines.append("**Affected URLs:**")
            for u in opp.affected_urls[:5]:
                lines.append(f"- {u}")
        lines.append("")

    if comparison:
        lines.append("## Competitor Comparison")
        lines.append(
            f"**{comparison.brand_domain}**: {comparison.brand_overall_score:.0f}/100  \n"
            f"**{comparison.competitor_domain}**: {comparison.competitor_overall_score:.0f}/100\n"
        )
        lines.append(comparison.summary + "\n")
        lines.append("| Topic | Ahead | Your site | Competitor |")
        lines.append("|---|---|---|---|")
        for gap in comparison.gaps:
            lines.append(f"| {gap.topic} | {gap.who_is_better} | {gap.brand_state} | {gap.competitor_state} |")
        lines.append("")

    if experiment_briefs:
        lines.append("## Experiment Briefs\n")
        for eb in experiment_briefs:
            lines.append(f"### {eb.title}")
            lines.append(f"**Hypothesis:** {eb.hypothesis}\n")
            lines.append(f"- **Control:** {eb.control_description}")
            lines.append(f"- **Variant:** {eb.variant_description}")
            lines.append(f"- **Primary metric:** {eb.primary_metric}")
            if eb.guardrail_metrics:
                lines.append(f"- **Guardrail metrics:** {', '.join(eb.guardrail_metrics)}")
            if eb.estimated_baseline_conversion_rate is not None:
                lines.append(f"- **Assumed baseline rate:** {eb.estimated_baseline_conversion_rate * 100:.1f}%")
            if eb.estimated_sample_size_per_variant:
                lines.append(f"- **Sample size per variant:** ~{eb.estimated_sample_size_per_variant:,}")
            if eb.estimated_duration_days:
                lines.append(f"- **Estimated duration:** ~{eb.estimated_duration_days} days")
            lines.append(f"- **Success criteria:** {eb.success_criteria}")
            if eb.risks:
                lines.append(f"- **Risks:** {', '.join(eb.risks)}")
            if eb.implementation_notes:
                lines.append(f"- **Implementation notes:** {eb.implementation_notes}")
            lines.append("")

    return "\n".join(lines)
