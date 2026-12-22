"""Validates the version-controlled regression dataset and replays its offline subset."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from ai_search_journey.evaluation import (
    CaseCategory,
    RegressionCase,
    RegressionDataset,
    build_offline_journey,
    check_expectations,
    format_result,
    load_dataset,
    load_fixture,
    run_dataset,
    run_offline_case,
)
from ai_search_journey.models import JourneyResult

DATASET_PATH = Path(__file__).resolve().parent.parent / "evals" / "search_journeys.v1.json"
DATASET = load_dataset(DATASET_PATH)
OFFLINE_CASES = [c for c in DATASET.cases if c.offline]


def _case(case_id: str) -> RegressionCase:
    return next(c for c in DATASET.cases if c.id == case_id)


# --- Dataset shape ------------------------------------------------------------------------


def test_dataset_has_at_least_twenty_cases_with_ids_and_categories() -> None:
    assert len(DATASET.cases) >= 20
    assert all(c.id and c.category for c in DATASET.cases)


def test_dataset_covers_every_category() -> None:
    assert {c.category for c in DATASET.cases} == set(CaseCategory)


def test_every_case_defines_structural_expectations() -> None:
    for case in DATASET.cases:
        exp = case.expected
        assert exp.intent is not None, case.id
        assert exp.fanout is not None, case.id
        assert exp.ranking is not None, case.id


def test_dataset_includes_constraint_and_citation_expectations() -> None:
    def blocks(case: RegressionCase) -> list:  # type: ignore[type-arg]
        return case.expectations(offline=True)

    with_constraints = [
        c for c in DATASET.cases
        if any(b.constraints or (b.intent and (b.intent.hard_constraints_mention
                                               or b.intent.open_after or b.intent.group_size))
               for b in blocks(c))
    ]
    with_citations = [
        c for c in DATASET.cases
        if any((b.answer and b.answer.min_citations)
               or {"citation_coverage", "source_diversity", "unsupported_claim_rate",
                   "evidence_coverage"} & b.metrics.keys()
               for b in blocks(c))
    ]
    assert len(with_constraints) >= 5
    assert len(with_citations) >= 3


def test_offline_subset_exists_and_fixtures_load() -> None:
    assert len(OFFLINE_CASES) >= 5
    for case in OFFLINE_CASES:
        assert case.fixture is not None
        fixture = load_fixture(DATASET_PATH.parent / case.fixture)
        assert fixture.question == case.query, case.id


def test_schema_rejects_exact_text_assertions_and_unknown_keys() -> None:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    raw["cases"][0]["expected"]["answer"]["summary_equals"] = "Halcyon is the best choice."
    with pytest.raises(ValidationError):
        RegressionDataset.model_validate(raw)


def test_schema_rejects_duplicate_ids_and_bad_categories() -> None:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    raw["cases"].append(dict(raw["cases"][0]))
    with pytest.raises(ValidationError, match="Duplicate case id"):
        RegressionDataset.model_validate(raw)

    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    raw["cases"][0]["category"] = "space_travel"
    with pytest.raises(ValidationError):
        RegressionDataset.model_validate(raw)


def test_fixture_expectations_require_a_fixture() -> None:
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))["cases"][0]
    raw["fixture"] = None
    with pytest.raises(ValidationError, match="no fixture"):
        RegressionCase.model_validate(raw)


# --- Offline (CI) execution ---------------------------------------------------------------


@pytest.mark.parametrize("case", OFFLINE_CASES, ids=lambda c: c.id)
def test_offline_case_passes(case: RegressionCase) -> None:
    result = run_offline_case(case, DATASET_PATH.parent)
    assert result.passed, format_result(result)
    assert result.checks, f"{case.id} ran no checks"


def test_run_dataset_offline_skips_live_only_cases() -> None:
    report = asyncio.run(run_dataset(DATASET_PATH))
    assert report.total == len(OFFLINE_CASES)
    assert report.passed


def test_run_dataset_with_live_runner_uses_shared_expectations_only() -> None:
    """A live run must not apply fixture-only (place_id) expectations."""
    case = _case("coffee-geekdom-group-evening")
    assert case.fixture is not None
    fixture = load_fixture(DATASET_PATH.parent / case.fixture)

    async def fake_live_runner(question: str) -> JourneyResult:
        journey = build_offline_journey(fixture)
        for rc in journey.ranking:  # live runs return different place IDs
            rc.candidate.place_id = f"live-{rc.candidate.place_id}"
        return journey

    report = asyncio.run(
        run_dataset(DATASET_PATH, live_runner=fake_live_runner, case_ids={case.id})
    )
    assert report.total == 1
    assert report.passed, format_result(report.results[0])
    assert not any(c.name.startswith("constraint.") for c in report.results[0].checks)


def test_live_runner_errors_are_recorded_per_case() -> None:
    async def failing_runner(question: str) -> JourneyResult:
        raise RuntimeError("quota exceeded")

    report = asyncio.run(
        run_dataset(DATASET_PATH, live_runner=failing_runner,
                    case_ids={"hours-denver-24h-gym", "distance-times-square-walkable-coffee"})
    )
    assert report.total == 2
    assert not report.passed
    assert all(r.error == "RuntimeError: quota exceeded" for r in report.results)


# --- Expectations detect regressions ------------------------------------------------------


def test_checks_detect_intent_regression() -> None:
    case = _case("coffee-geekdom-group-evening")
    assert case.fixture is not None
    journey = build_offline_journey(load_fixture(DATASET_PATH.parent / case.fixture))
    journey.intent.open_after = None
    journey.intent.preferences = ["cheap"]

    failed = {c.name for c in check_expectations(journey, case) if not c.passed}
    assert {"intent.open_after", "intent.preferences_mention.quiet"} <= failed


def test_checks_detect_ranking_regression() -> None:
    case = _case("distance-alamo-heights-auto-repair")
    assert case.fixture is not None
    journey = build_offline_journey(load_fixture(DATASET_PATH.parent / case.fixture))
    journey.ranking.reverse()
    for rank, rc in enumerate(journey.ranking, 1):
        rc.rank = rank

    failed = {c.name for c in check_expectations(journey, case, offline=True) if not c.passed}
    assert "ranking.top1" in failed
    assert "ranking.order.auto-near<auto-mid" in failed


def test_keyword_matching_tolerates_llm_wording() -> None:
    case = _case("healthcare-baltimore-primary-care")
    assert case.fixture is not None
    journey = build_offline_journey(load_fixture(DATASET_PATH.parent / case.fixture))
    journey.intent.category = "Primary Care Physician"
    journey.intent.hard_constraints = ["must be taking New Patients", "Open Saturdays"]

    assert all(c.passed for c in check_expectations(journey, case) if c.name.startswith("intent."))
