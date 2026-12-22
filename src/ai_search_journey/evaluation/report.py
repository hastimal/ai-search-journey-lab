"""Human-readable and JSON rendering of evaluation results."""

from ai_search_journey.evaluation.models import (
    EvaluationReport,
    EvaluationResult,
    MetricResult,
    MetricStatus,
)

_STATUS_LABEL = {
    MetricStatus.PASS: "PASS",
    MetricStatus.FAIL: "FAIL",
    MetricStatus.INFO: "info",
    MetricStatus.NOT_APPLICABLE: "n/a",
}


def _format_value(metric: MetricResult) -> str:
    if metric.value is None:
        return "-"
    if metric.numerator is not None and metric.denominator is not None:
        return f"{metric.value:.2f} ({metric.numerator}/{metric.denominator})"
    return f"{metric.value:.2f}"


def _format_threshold(metric: MetricResult) -> str:
    t = metric.threshold
    if t is None:
        return ""
    parts = []
    if t.min_value is not None:
        parts.append(f">= {t.min_value:g}")
    if t.max_value is not None:
        parts.append(f"<= {t.max_value:g}")
    return " and ".join(parts)


def format_result(result: EvaluationResult) -> str:
    """Render one EvaluationResult as a plain-text block."""
    title = result.case_id or "journey"
    category = f" [{result.category}]" if result.category else ""
    lines = [
        f"{'PASS' if result.passed else 'FAIL'}  {title}{category}",
        f"      {result.question}",
    ]
    if result.error:
        lines.append(f"      error: {result.error}")
        return "\n".join(lines)

    for m in result.metrics:
        threshold = _format_threshold(m)
        suffix = f"  (threshold {threshold})" if threshold else ""
        lines.append(
            f"      {_STATUS_LABEL[m.status]:<4}  {m.name:<24} {_format_value(m)}{suffix}"
        )
    failed_checks = [c for c in result.checks if not c.passed]
    lines.append(
        f"      checks: {len(result.checks) - len(failed_checks)}/{len(result.checks)} passed"
    )
    for c in failed_checks:
        lines.append(f"        x {c.name}: {c.message}")
    return "\n".join(lines)


def format_report(report: EvaluationReport) -> str:
    """Render an EvaluationReport as plain text with a summary line."""
    blocks = [format_result(r) for r in report.results]
    if report.stability is not None:
        blocks.append(f"stability: {_format_value(report.stability)}")
    header = f"Search Journey evaluation: {report.dataset_id or 'ad-hoc'}"
    summary = f"{report.passed_count}/{report.total} cases passed"
    return "\n\n".join([header, *blocks, summary])


def to_json(model: EvaluationResult | EvaluationReport, *, indent: int = 2) -> str:
    """Serialize a result or report to JSON (includes computed pass/fail fields)."""
    return model.model_dump_json(indent=indent)
