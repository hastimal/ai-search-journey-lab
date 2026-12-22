"""Regression dataset schema and structural expectation checks.

Expectations describe *structural properties* of a journey (intent fields, fan-out shape,
constraint statuses, ranking invariants, evidence/citation levels). They never compare exact
LLM wording: text expectations are case-insensitive keyword matches where any listed keyword
is enough.
"""

import json
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ai_search_journey.evaluation.models import CheckResult, MetricThreshold
from ai_search_journey.models import (
    ConstraintStatus,
    IntentType,
    JourneyResult,
    ToolName,
)


class CaseCategory(str, Enum):
    """Query categories covered by the regression dataset."""

    COFFEE_RESTAURANT = "coffee_restaurant"
    HEALTHCARE = "healthcare"
    UNIVERSITY_AREA = "university_area"
    LOCAL_SERVICE = "local_service"
    MULTI_CONSTRAINT = "multi_constraint"
    HOURS = "hours"
    RATING_REVIEW = "rating_review"
    DISTANCE = "distance"


class _Strict(BaseModel):
    """Reject unknown keys so typos in the dataset fail loudly."""

    model_config = ConfigDict(extra="forbid")


class IntentExpectations(_Strict):
    """Expected properties of the extracted SearchIntent."""

    intent_types_include: list[IntentType] = Field(default_factory=list)
    intent_types_exclude: list[IntentType] = Field(default_factory=list)
    category_any_of: list[str] = Field(default_factory=list)
    reference_location_any_of: list[str] = Field(default_factory=list)
    group_size: Optional[int] = None
    open_after: Optional[str] = None
    open_before: Optional[str] = None
    hard_constraints_mention: list[list[str]] = Field(
        default_factory=list,
        description="Each inner list is a keyword group; some hard constraint must match it.",
    )
    preferences_mention: list[list[str]] = Field(default_factory=list)
    requested_result_count: Optional[int] = None


class FanoutExpectations(_Strict):
    """Expected shape of the query fan-out."""

    min_tasks: Optional[int] = None
    max_tasks: Optional[int] = None
    tools_required: list[ToolName] = Field(default_factory=list)


class ConstraintExpectation(_Strict):
    """Expected status of one constraint for one candidate (identified by place_id)."""

    place_id: str
    constraint_contains: str
    status: ConstraintStatus


class RankingExpectations(_Strict):
    """Ranking invariants that must hold regardless of score tuning."""

    min_results: Optional[int] = None
    top1_no_hard_failures: bool = False
    top1_any_of: list[str] = Field(default_factory=list, description="Allowed #1 place_ids.")
    top_n_include: list[str] = Field(default_factory=list, description="place_ids in top-N.")
    top_n_exclude: list[str] = Field(default_factory=list, description="place_ids not in top-N.")
    ordered_before: list[tuple[str, str]] = Field(
        default_factory=list, description="Pairs (a, b): place a must rank above place b."
    )


class AnswerExpectations(_Strict):
    """Expected structural properties of the grounded answer."""

    required: bool = False
    min_citations: Optional[int] = None
    recommendations_match_ranking: bool = False


class CaseExpectations(_Strict):
    """All structural expectations for a regression case."""

    intent: Optional[IntentExpectations] = None
    fanout: Optional[FanoutExpectations] = None
    constraints: list[ConstraintExpectation] = Field(default_factory=list)
    ranking: Optional[RankingExpectations] = None
    answer: Optional[AnswerExpectations] = None
    metrics: dict[str, MetricThreshold] = Field(
        default_factory=dict,
        description="Metric thresholds, e.g. {'citation_coverage': {'min_value': 0.5}}.",
    )


class RegressionCase(_Strict):
    """One representative Search Journey prompt plus its structural expectations."""

    id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    category: CaseCategory
    query: str = Field(min_length=1)
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    fixture: Optional[str] = Field(
        default=None,
        description="Path (relative to the dataset file) of an offline replay fixture.",
    )
    top_n: int = Field(default=3, gt=0)
    expected: CaseExpectations = Field(
        description="Expectations that hold for both live runs and offline fixture replays.",
    )
    fixture_expected: Optional[CaseExpectations] = Field(
        default=None,
        description="Extra expectations applied only when replaying the fixture "
        "(e.g. checks on fixture place_ids).",
    )

    @model_validator(mode="after")
    def _fixture_expectations_need_fixture(self) -> "RegressionCase":
        if self.fixture_expected is not None and self.fixture is None:
            raise ValueError(f"Case {self.id} sets fixture_expected but has no fixture.")
        return self

    @property
    def offline(self) -> bool:
        """True when the case can run deterministically in CI from a fixture."""
        return self.fixture is not None

    def expectations(self, *, offline: bool) -> list[CaseExpectations]:
        """Expectation blocks that apply to a live run or an offline replay."""
        if offline and self.fixture_expected is not None:
            return [self.expected, self.fixture_expected]
        return [self.expected]

    def thresholds(self, *, offline: bool) -> dict[str, MetricThreshold]:
        """Merged metric thresholds (fixture thresholds override shared ones offline)."""
        merged: dict[str, MetricThreshold] = {}
        for exp in self.expectations(offline=offline):
            merged.update(exp.metrics)
        return merged


class RegressionDataset(_Strict):
    """A versioned collection of regression cases."""

    dataset_id: str
    version: str
    description: str = ""
    cases: list[RegressionCase]

    @model_validator(mode="after")
    def _unique_ids(self) -> "RegressionDataset":
        seen: set[str] = set()
        for case in self.cases:
            if case.id in seen:
                raise ValueError(f"Duplicate case id: {case.id}")
            seen.add(case.id)
        return self


def load_dataset(path: str | Path) -> RegressionDataset:
    """Load and validate a regression dataset JSON file."""
    return RegressionDataset.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def _mentions(text: Optional[str], keywords: list[str]) -> bool:
    lowered = (text or "").lower()
    return any(k.lower() in lowered for k in keywords)


def _check(name: str, passed: bool, expected: object, actual: object) -> CheckResult:
    return CheckResult(
        name=name,
        passed=passed,
        expected=expected,
        actual=actual,
        message="ok" if passed else f"expected {expected!r}, got {actual!r}",
    )


def _intent_checks(result: JourneyResult, exp: IntentExpectations) -> list[CheckResult]:
    intent = result.intent
    checks: list[CheckResult] = []
    actual_types = sorted(t.value for t in intent.intent_types)
    for t in exp.intent_types_include:
        checks.append(
            _check(f"intent.types_include.{t.value}", t in intent.intent_types, t.value,
                   actual_types)
        )
    for t in exp.intent_types_exclude:
        checks.append(
            _check(f"intent.types_exclude.{t.value}", t not in intent.intent_types,
                   f"not {t.value}", actual_types)
        )
    if exp.category_any_of:
        checks.append(
            _check("intent.category", _mentions(intent.category, exp.category_any_of),
                   exp.category_any_of, intent.category)
        )
    if exp.reference_location_any_of:
        checks.append(
            _check("intent.reference_location",
                   _mentions(intent.reference_location, exp.reference_location_any_of),
                   exp.reference_location_any_of, intent.reference_location)
        )
    for field in ("group_size", "open_after", "open_before", "requested_result_count"):
        expected_value = getattr(exp, field)
        if expected_value is not None:
            actual_value = getattr(intent, field)
            checks.append(
                _check(f"intent.{field}", actual_value == expected_value, expected_value,
                       actual_value)
            )
    for group in exp.hard_constraints_mention:
        checks.append(
            _check(f"intent.hard_constraints_mention.{group[0]}",
                   any(_mentions(c, group) for c in intent.hard_constraints),
                   group, intent.hard_constraints)
        )
    for group in exp.preferences_mention:
        checks.append(
            _check(f"intent.preferences_mention.{group[0]}",
                   any(_mentions(p, group) for p in intent.preferences),
                   group, intent.preferences)
        )
    return checks


def _fanout_checks(result: JourneyResult, exp: FanoutExpectations) -> list[CheckResult]:
    checks: list[CheckResult] = []
    count = len(result.fanout)
    if exp.min_tasks is not None:
        checks.append(_check("fanout.min_tasks", count >= exp.min_tasks, exp.min_tasks, count))
    if exp.max_tasks is not None:
        checks.append(_check("fanout.max_tasks", count <= exp.max_tasks, exp.max_tasks, count))
    tools = sorted({q.tool.value for q in result.fanout})
    for tool in exp.tools_required:
        checks.append(
            _check(f"fanout.tool.{tool.value}", tool.value in tools, tool.value, tools)
        )
    return checks


def _constraint_checks(
    result: JourneyResult, exps: list[ConstraintExpectation]
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    by_id = {rc.candidate.place_id: rc for rc in result.ranking}
    for exp in exps:
        name = f"constraint.{exp.place_id}.{exp.constraint_contains}"
        rc = by_id.get(exp.place_id)
        if rc is None:
            checks.append(_check(name, False, exp.status.value, "candidate not ranked"))
            continue
        match = next(
            (cr for cr in rc.constraint_results
             if exp.constraint_contains.lower() in cr.constraint.lower()),
            None,
        )
        actual = match.status.value if match else "constraint not evaluated"
        checks.append(_check(name, actual == exp.status.value, exp.status.value, actual))
    return checks


def _ranking_checks(
    result: JourneyResult, exp: RankingExpectations, top_n: int
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    ranking = result.ranking
    top_ids = [rc.candidate.place_id for rc in ranking[:top_n]]
    positions = {rc.candidate.place_id: rc.rank for rc in ranking}

    if exp.min_results is not None:
        checks.append(
            _check("ranking.min_results", len(ranking) >= exp.min_results, exp.min_results,
                   len(ranking))
        )
    if exp.top1_no_hard_failures:
        failed = ranking[0].hard_failed if ranking else None
        checks.append(_check("ranking.top1_no_hard_failures", failed == 0, 0, failed))
    if exp.top1_any_of:
        top1 = top_ids[0] if top_ids else None
        checks.append(_check("ranking.top1", top1 in exp.top1_any_of, exp.top1_any_of, top1))
    for pid in exp.top_n_include:
        checks.append(_check(f"ranking.top_n_include.{pid}", pid in top_ids, pid, top_ids))
    for pid in exp.top_n_exclude:
        checks.append(
            _check(f"ranking.top_n_exclude.{pid}", pid not in top_ids, f"not {pid}", top_ids)
        )
    for above, below in exp.ordered_before:
        pa, pb = positions.get(above), positions.get(below)
        ok = pa is not None and pb is not None and pa < pb
        checks.append(
            _check(f"ranking.order.{above}<{below}", ok, f"{above} above {below}",
                   {above: pa, below: pb})
        )
    return checks


def _answer_checks(
    result: JourneyResult, exp: AnswerExpectations, top_n: int
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    answer = result.answer
    if exp.required:
        checks.append(_check("answer.present", answer is not None, True, answer is not None))
    if answer is None:
        return checks
    if exp.min_citations is not None:
        n = len(answer.citations)
        checks.append(_check("answer.min_citations", n >= exp.min_citations, exp.min_citations, n))
    if exp.recommendations_match_ranking:
        expected_names = [rc.candidate.name for rc in result.ranking[:top_n]]
        actual_names = [r.candidate_name for r in answer.recommendations]
        checks.append(
            _check("answer.recommendations_match_ranking", actual_names == expected_names,
                   expected_names, actual_names)
        )
    return checks


def check_expectations(
    result: JourneyResult,
    case: RegressionCase,
    *,
    offline: bool = False,
) -> list[CheckResult]:
    """Run every structural expectation of a case against a journey result.

    ``offline=True`` also applies the case's ``fixture_expected`` block.
    """
    checks: list[CheckResult] = []
    for exp in case.expectations(offline=offline):
        if exp.intent:
            checks.extend(_intent_checks(result, exp.intent))
        if exp.fanout:
            checks.extend(_fanout_checks(result, exp.fanout))
        checks.extend(_constraint_checks(result, exp.constraints))
        if exp.ranking:
            checks.extend(_ranking_checks(result, exp.ranking, case.top_n))
        if exp.answer:
            checks.extend(_answer_checks(result, exp.answer, case.top_n))
    return checks
