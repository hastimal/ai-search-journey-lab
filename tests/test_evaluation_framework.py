"""Tests for the Search Journey evaluation framework (metrics, schema, reporting, CLI)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from ai_search_journey.cli import main
from ai_search_journey.evaluation import (
    EVALUATION_SCHEMA_VERSION,
    EvaluationReport,
    EvaluationResult,
    MetricResult,
    MetricStatus,
    MetricThreshold,
    apply_threshold,
    build_offline_journey,
    citation_coverage,
    constraint_coverage,
    evaluate_journey,
    format_report,
    format_result,
    load_fixture,
    recommendation_stability,
    source_diversity,
    to_json,
    unsupported_claim_rate,
)
from ai_search_journey.evaluation.metrics import source_domain
from ai_search_journey.models import (
    Candidate,
    ConstraintResult,
    ConstraintStatus,
    FinalRecommendation,
    GroundedAnswer,
    JourneyResult,
    RankedCandidate,
    SearchIntent,
)

EVALS_DIR = Path(__file__).resolve().parent.parent / "evals"
FIXTURES = EVALS_DIR / "fixtures"


def _journey(fixture_name: str) -> JourneyResult:
    return build_offline_journey(load_fixture(FIXTURES / fixture_name))


def _ranked(place_id: str, statuses: list[tuple[str, ConstraintStatus]]) -> RankedCandidate:
    return RankedCandidate(
        candidate=Candidate(place_id=place_id, name=place_id.title()),
        score=0.0,
        constraint_results=[ConstraintResult(constraint=c, status=s) for c, s in statuses],
    )


# --- Representative evaluation case 1: well-grounded multi-source journey -----------------


def test_well_grounded_journey_scores_full_citation_and_zero_unsupported() -> None:
    evaluation = evaluate_journey(_journey("coffee_geekdom_group_evening.json"))

    assert evaluation.passed
    citation = evaluation.metric("citation_coverage")
    assert citation is not None
    assert (citation.value, citation.numerator, citation.denominator) == (1.0, 4, 4)
    assert citation.status == MetricStatus.INFO  # no threshold configured
    diversity = evaluation.metric("source_diversity")
    assert diversity is not None
    assert diversity.value == 3.0
    # Grounding redirect URLs are unwrapped to publisher domains via the source title.
    assert diversity.details["domains"] == ["expressnews.com", "sacurrent.com", "yelp.com"]
    assert diversity.details["source_types"] == ["google_places", "google_search"]

    unsupported = evaluation.metric("unsupported_claim_rate")
    assert unsupported is not None and unsupported.value == 0.0

    coverage = evaluation.metric("constraint_coverage")
    assert coverage is not None
    assert (coverage.numerator, coverage.denominator) == (10, 15)
    assert coverage.details["unknown"] == 5


# --- Representative evaluation case 2: Places-only journey with sparse evidence ------------


def test_places_only_journey_marks_citation_metrics_not_applicable() -> None:
    evaluation = evaluate_journey(_journey("rating_pike_place_bakery.json"))

    citation = evaluation.metric("citation_coverage")
    unsupported = evaluation.metric("unsupported_claim_rate")
    diversity = evaluation.metric("source_diversity")
    assert citation is not None and citation.status == MetricStatus.NOT_APPLICABLE
    assert citation.value is None
    # No answer recorded and none synthesized for this fixture.
    assert unsupported is not None and unsupported.status == MetricStatus.NOT_APPLICABLE
    assert diversity is not None and diversity.value == 0.0
    assert diversity.details["source_types"] == ["google_places"]
    # N/A metrics never fail a case, even with thresholds configured.
    thresholded = evaluate_journey(
        _journey("rating_pike_place_bakery.json"),
        thresholds={"citation_coverage": MetricThreshold(min_value=1.0)},
    )
    assert thresholded.passed


# --- Representative evaluation case 3: answer that drifts from retrieved evidence ----------


def test_answer_with_invented_candidate_and_citation_is_flagged() -> None:
    journey = _journey("coffee_geekdom_group_evening.json")
    assert journey.answer is not None
    real = journey.answer.recommendations[0]
    journey.answer = GroundedAnswer(
        summary="Drifted answer",
        recommendations=[
            real,
            FinalRecommendation(rank=2, candidate_name="Imaginary Espresso", summary="Invented."),
        ],
        citations=["https://fabricated.example.com/review"],
    )

    evaluation = evaluate_journey(
        journey, thresholds={"unsupported_claim_rate": MetricThreshold(max_value=0.0)}
    )

    metric = evaluation.metric("unsupported_claim_rate")
    assert metric is not None
    assert (metric.numerator, metric.denominator) == (2, 3)
    assert metric.status == MetricStatus.FAIL
    assert any("Imaginary Espresso" in u for u in metric.details["unsupported"])
    assert any("fabricated.example.com" in u for u in metric.details["unsupported"])
    assert not evaluation.passed


# --- Metric definitions -------------------------------------------------------------------


def test_constraint_coverage_counts_unknown_as_unresolved() -> None:
    journey = JourneyResult(
        question="q",
        intent=SearchIntent(),
        ranking=[
            _ranked("a", [("open", ConstraintStatus.SUPPORTED), ("quiet (Preference)",
                                                                 ConstraintStatus.UNKNOWN)]),
            _ranked("b", [("open", ConstraintStatus.NOT_SATISFIED), ("quiet (Preference)",
                                                                     ConstraintStatus.UNKNOWN)]),
        ],
    )
    metric = constraint_coverage(journey)
    assert metric.value == 0.5
    assert metric.details["hard_unknown"] == 0
    assert metric.details["unknown"] == 2


def test_constraint_coverage_only_considers_top_n() -> None:
    journey = JourneyResult(
        question="q",
        intent=SearchIntent(),
        ranking=[
            _ranked("a", [("open", ConstraintStatus.SUPPORTED)]),
            _ranked("b", [("open", ConstraintStatus.UNKNOWN)]),
        ],
    )
    assert constraint_coverage(journey, top_n=1).value == 1.0
    assert constraint_coverage(journey, top_n=2).value == 0.5


def test_metrics_without_data_are_not_applicable() -> None:
    empty = JourneyResult(question="q", intent=SearchIntent())
    for metric in evaluate_journey(empty).metrics:
        assert metric.status == MetricStatus.NOT_APPLICABLE, metric.name
    assert citation_coverage(empty).value is None
    assert source_diversity(empty).value is None
    assert unsupported_claim_rate(empty).value is None


@pytest.mark.parametrize(
    ("url", "title", "expected"),
    [
        ("https://vertexaisearch.cloud.google.com/grounding-api-redirect/x", "yelp.com",
         "yelp.com"),
        ("https://www.example.org/page", None, "example.org"),
        ("https://vertexaisearch.cloud.google.com/grounding-api-redirect/x", "Some Blog Post",
         "vertexaisearch.cloud.google.com"),
        (None, None, None),
    ],
)
def test_source_domain_resolution(url: str | None, title: str | None, expected: str | None) -> None:
    assert source_domain(url, title) == expected


def test_recommendation_stability_across_runs() -> None:
    run_a = _journey("coffee_geekdom_group_evening.json")
    run_b = _journey("coffee_geekdom_group_evening.json")
    identical = recommendation_stability([run_a, run_b])
    assert identical.value == 1.0
    assert identical.details["top1_agreement"] == 1.0

    shuffled = run_b.model_copy(deep=True)
    shuffled.ranking = [shuffled.ranking[3], *shuffled.ranking[:2]]  # rosella now #1
    partial = recommendation_stability([run_a, shuffled])
    assert partial.value == pytest.approx(0.5)  # |{h,c}| / |{h,c,b,r}|
    assert partial.details["top1_agreement"] == 0.0

    assert recommendation_stability([run_a]).status == MetricStatus.NOT_APPLICABLE


# --- Thresholds, schema, rendering --------------------------------------------------------


def test_apply_threshold_statuses() -> None:
    metric = MetricResult(name="m", value=0.5)
    assert apply_threshold(metric, None).status == MetricStatus.INFO
    assert apply_threshold(metric, MetricThreshold(min_value=0.5)).status == MetricStatus.PASS
    assert apply_threshold(metric, MetricThreshold(min_value=0.6)).status == MetricStatus.FAIL
    assert apply_threshold(metric, MetricThreshold(max_value=0.4)).status == MetricStatus.FAIL
    na = MetricResult(name="m", status=MetricStatus.NOT_APPLICABLE)
    assert apply_threshold(na, MetricThreshold(min_value=1)).status == MetricStatus.NOT_APPLICABLE


def test_results_are_machine_readable_and_round_trip() -> None:
    evaluation = evaluate_journey(_journey("distance_alamo_heights_auto_repair.json"),
                                  case_id="demo")
    payload = json.loads(to_json(evaluation))
    assert payload["schema_version"] == EVALUATION_SCHEMA_VERSION
    assert payload["passed"] is True
    assert {m["name"] for m in payload["metrics"]} >= {
        "constraint_coverage",
        "citation_coverage",
        "evidence_coverage",
        "source_diversity",
        "rank_movement",
        "unsupported_claim_rate",
    }
    restored = EvaluationResult.model_validate(payload)
    assert restored.metrics == evaluation.metrics

    report = EvaluationReport(results=[evaluation])
    report_payload = json.loads(to_json(report))
    assert (report_payload["total"], report_payload["passed_count"]) == (1, 1)


def test_human_readable_output_shows_failures() -> None:
    evaluation = evaluate_journey(
        _journey("hours_late_night_pharmacy.json"),
        case_id="pharmacy",
        thresholds={"constraint_coverage": MetricThreshold(min_value=0.99)},
    )
    text = format_result(evaluation)
    assert text.startswith("FAIL  pharmacy")
    assert "FAIL  constraint_coverage" in text
    assert "(threshold >= 0.99)" in text
    assert "n/a   citation_coverage" in text
    assert "0/1 cases passed" in format_report(EvaluationReport(results=[evaluation]))


def test_evaluation_runs_without_streamlit() -> None:
    code = (
        "import sys, ai_search_journey.evaluation as e\n"
        "assert 'streamlit' not in sys.modules, 'evaluation must not import streamlit'\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


# --- CLI ----------------------------------------------------------------------------------


def test_cli_eval_runs_offline_dataset(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    exit_code = main(
        ["eval", "--dataset", str(EVALS_DIR / "search_journeys.v1.json"), "--json", str(out)]
    )
    assert exit_code == 0
    assert "cases passed" in capsys.readouterr().out
    report = EvaluationReport.model_validate(json.loads(out.read_text(encoding="utf-8")))
    assert report.total >= 3 and report.passed


def test_cli_eval_missing_dataset_returns_error(tmp_path: Path) -> None:
    assert main(["eval", "--dataset", str(tmp_path / "missing.json")]) == 2
