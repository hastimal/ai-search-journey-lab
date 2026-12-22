"""Search Journey evaluation framework.

Measures the quality and stability of journey executions (constraint coverage, citation
coverage, evidence coverage, source diversity, rank movement, unsupported claims, and
recommendation stability), independently of Streamlit. See docs/evaluation.md.
"""

from ai_search_journey.evaluation.dataset import (
    CaseCategory,
    RegressionCase,
    RegressionDataset,
    check_expectations,
    load_dataset,
)
from ai_search_journey.evaluation.evaluator import apply_threshold, evaluate_journey
from ai_search_journey.evaluation.fixtures import (
    JourneyFixture,
    build_offline_journey,
    load_fixture,
)
from ai_search_journey.evaluation.metrics import (
    citation_coverage,
    constraint_coverage,
    evidence_coverage,
    hard_constraint_support,
    rank_movement,
    recommendation_stability,
    source_diversity,
    unsupported_claim_rate,
)
from ai_search_journey.evaluation.models import (
    EVALUATION_SCHEMA_VERSION,
    CheckResult,
    EvaluationReport,
    EvaluationResult,
    MetricResult,
    MetricStatus,
    MetricThreshold,
)
from ai_search_journey.evaluation.report import format_report, format_result, to_json
from ai_search_journey.evaluation.runner import evaluate_case, run_dataset, run_offline_case

__all__ = [
    "EVALUATION_SCHEMA_VERSION",
    "CaseCategory",
    "CheckResult",
    "EvaluationReport",
    "EvaluationResult",
    "JourneyFixture",
    "MetricResult",
    "MetricStatus",
    "MetricThreshold",
    "RegressionCase",
    "RegressionDataset",
    "apply_threshold",
    "build_offline_journey",
    "check_expectations",
    "citation_coverage",
    "constraint_coverage",
    "evaluate_case",
    "evaluate_journey",
    "evidence_coverage",
    "format_report",
    "format_result",
    "hard_constraint_support",
    "load_dataset",
    "load_fixture",
    "rank_movement",
    "recommendation_stability",
    "run_dataset",
    "run_offline_case",
    "source_diversity",
    "to_json",
    "unsupported_claim_rate",
]
