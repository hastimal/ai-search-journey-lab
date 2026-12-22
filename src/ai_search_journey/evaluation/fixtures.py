"""Offline journey fixtures: replay recorded retrieval data through the deterministic pipeline.

A fixture stores what the LLM and retrieval stages produced (intent, fan-out, Places results,
Search grounding results). ``build_offline_journey`` feeds that into the real deterministic
stages (normalize -> aggregate evidence -> evaluate constraints -> rank), so regressions in those
stages surface in CI without API keys or network access.
"""

import json
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from ai_search_journey.answer import _collect_citations_from_ranked
from ai_search_journey.constraints import evaluate_constraints
from ai_search_journey.evidence import aggregate_evidence
from ai_search_journey.models import (
    Candidate,
    FanoutQuery,
    FinalRecommendation,
    GroundedAnswer,
    JourneyResult,
    RankedCandidate,
    ReferenceLocation,
    RetrievalOccurrence,
    SearchGroundingResult,
    SearchIntent,
)
from ai_search_journey.normalize import normalize_candidates
from ai_search_journey.ranking import rank_candidates


class PlacesTaskFixture(BaseModel):
    """Recorded result of one google_places fan-out task, in retrieval order."""

    task_id: str
    query: str
    candidates: list[Candidate] = Field(default_factory=list)


class JourneyFixture(BaseModel):
    """Recorded inputs for an offline, deterministic journey replay."""

    question: str
    intent: SearchIntent
    fanout: list[FanoutQuery] = Field(default_factory=list)
    reference_location: Optional[ReferenceLocation] = None
    places_results: list[PlacesTaskFixture] = Field(default_factory=list)
    search_results: list[SearchGroundingResult] = Field(default_factory=list)
    answer: Optional[GroundedAnswer] = None
    template_answer: bool = Field(
        default=False,
        description="Build a deterministic answer from the ranking when no answer is recorded.",
    )


def load_fixture(path: str | Path) -> JourneyFixture:
    """Load and validate a JSON journey fixture."""
    return JourneyFixture.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def _with_provenance(task: PlacesTaskFixture) -> list[Candidate]:
    """Attach 1-indexed retrieval positions and task IDs, as the Places stage would."""
    stamped: list[Candidate] = []
    for position, cand in enumerate(task.candidates, 1):
        occurrence = RetrievalOccurrence(
            query_task_id=task.task_id,
            query_text=task.query,
            position=position,
            place_id=cand.place_id,
        )
        stamped.append(
            cand.model_copy(
                update={
                    "retrieval_task_ids": [*cand.retrieval_task_ids, task.task_id],
                    "retrieval_occurrences": [*cand.retrieval_occurrences, occurrence],
                }
            )
        )
    return stamped


def build_template_answer(top: list[RankedCandidate]) -> GroundedAnswer:
    """Deterministic stand-in for Gemini answer synthesis, mirroring its validation rules."""
    recommendations: list[FinalRecommendation] = []
    for rc in top:
        sources: list[str] = []
        why: list[str] = []
        for cr in rc.constraint_results:
            for s in cr.supporting_evidence:
                label = "Google Places" if s.source_type == "google_places" else "Google Search"
                if label not in sources:
                    sources.append(label)
            if cr.status.value == "supported":
                why.append(cr.constraint)
        recommendations.append(
            FinalRecommendation(
                rank=rc.rank,
                candidate_name=rc.candidate.name,
                summary=f"{rc.candidate.name} ranked #{rc.rank} with score {rc.score:.1f}.",
                why_it_matches=why,
                unknowns=[
                    cr.constraint for cr in rc.constraint_results if cr.status.value == "unknown"
                ],
                evidence_sources=sources,
                maps_url=rc.candidate.google_maps_url,
            )
        )
    return GroundedAnswer(
        summary="Template answer generated offline from the deterministic ranking.",
        recommendations=recommendations,
        citations=_collect_citations_from_ranked(top, max_candidates=len(top)),
    )


def build_offline_journey(fixture: JourneyFixture, *, top_n: int = 3) -> JourneyResult:
    """Replay a fixture through the deterministic journey stages and return a JourneyResult."""
    intent = fixture.intent
    canonical = normalize_candidates(
        [_with_provenance(task) for task in fixture.places_results],
        reference_location=intent.reference_location,
    )
    primary_task = fixture.places_results[0].task_id if fixture.places_results else "F1"
    evidence_result = aggregate_evidence(
        canonical, fixture.search_results, places_task_id=primary_task
    )
    constraint_result = evaluate_constraints(intent, evidence_result.candidates)
    ranking = rank_candidates(constraint_result, reference_location=fixture.reference_location)

    answer = fixture.answer
    if answer is None and fixture.template_answer and ranking:
        answer = build_template_answer(ranking[:top_n])

    all_evidence = [
        ev
        for ce in evidence_result.candidates
        for ev in (*ce.structured_evidence, *ce.search_evidence)
    ]
    return JourneyResult(
        question=fixture.question,
        intent=intent,
        fanout=fixture.fanout,
        reference_location=fixture.reference_location,
        candidates=canonical,
        search_results=fixture.search_results,
        evidence_result=evidence_result,
        constraint_result=constraint_result,
        evidence=all_evidence,
        ranking=ranking,
        answer=answer,
        trace_steps=["offline fixture replay"],
    )
