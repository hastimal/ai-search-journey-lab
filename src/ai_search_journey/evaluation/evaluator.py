"""Evaluate a completed JourneyResult into a machine-readable EvaluationResult."""

from typing import Mapping, Optional, Sequence

from ai_search_journey.evaluation.metrics import SINGLE_RUN_METRICS
from ai_search_journey.evaluation.models import (
    CheckResult,
    EvaluationResult,
    MetricResult,
    MetricStatus,
    MetricThreshold,
)
from ai_search_journey.models import JourneyResult


def apply_threshold(metric: MetricResult, threshold: Optional[MetricThreshold]) -> MetricResult:
    """Set a metric's PASS/FAIL status from a threshold. NOT_APPLICABLE metrics are left as is."""
    if metric.status == MetricStatus.NOT_APPLICABLE or metric.value is None:
        return metric
    if threshold is None:
        return metric.model_copy(update={"status": MetricStatus.INFO})
    status = MetricStatus.PASS if threshold.check(metric.value) else MetricStatus.FAIL
    return metric.model_copy(update={"status": status, "threshold": threshold})


def evaluate_journey(
    result: JourneyResult,
    *,
    case_id: Optional[str] = None,
    category: Optional[str] = None,
    top_n: int = 3,
    thresholds: Optional[Mapping[str, MetricThreshold]] = None,
    checks: Optional[Sequence[CheckResult]] = None,
) -> EvaluationResult:
    """Compute every single-run metric for a journey and apply optional thresholds.

    Args:
        result: A completed journey (live or built offline from a fixture).
        case_id: Optional dataset case identifier.
        category: Optional dataset case category.
        top_n: How many top-ranked candidates the metrics consider.
        thresholds: Optional ``{metric_name: MetricThreshold}``; metrics without one are INFO.
        checks: Optional structural checks already computed for this journey.
    """
    thresholds = thresholds or {}
    metrics: list[MetricResult] = []
    for metric_fn in SINGLE_RUN_METRICS:
        metric = metric_fn(result, top_n)
        metrics.append(apply_threshold(metric, thresholds.get(metric.name)))
    return EvaluationResult(
        case_id=case_id,
        category=category,
        question=result.question,
        top_n=top_n,
        metrics=metrics,
        checks=list(checks or []),
    )
