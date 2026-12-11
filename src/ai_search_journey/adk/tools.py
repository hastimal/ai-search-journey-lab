"""ADK-style tool wrappers for AI Search Journey retrieval components.

These tools wrap existing functions (places.py, search.py, etc.) without duplicating
business logic, providing clean, typed interfaces for orchestration.
"""

from typing import Any, Optional

from ai_search_journey.models import (
    Candidate,
    FanoutQuery,
    ReferenceLocation,
    SearchGroundingResult,
    ToolName,
)
from ai_search_journey.places import resolve_reference_location, search_places
from ai_search_journey.search import search_web


async def places_retrieval_tool(
    query: str,
    *,
    task_id: Optional[str] = None,
    goal: str = "Candidate Discovery",
    max_results: int = 10,
) -> list[Candidate]:
    """Retrieve candidate places from Google Places API (New).

    Wraps ai_search_journey.places.search_places.
    """
    task = FanoutQuery(
        task_id=task_id,
        goal=goal,
        query=query,
        tool=ToolName.GOOGLE_PLACES,
    )
    return await search_places(task, max_results=max_results)


async def search_grounding_tool(
    query: str,
    *,
    task_id: Optional[str] = None,
    goal: str = "Web Grounding",
) -> SearchGroundingResult:
    """Retrieve web grounding evidence using Gemini + Google Search Grounding.

    Wraps ai_search_journey.search.search_web.
    """
    task = FanoutQuery(
        task_id=task_id,
        goal=goal,
        query=query,
        tool=ToolName.GOOGLE_SEARCH,
    )
    return await search_web(task)


async def reference_location_tool(
    location_query: str,
) -> Optional[ReferenceLocation]:
    """Resolve a geographic reference location anchor using Google Places API (New).

    Wraps ai_search_journey.places.resolve_reference_location.
    """
    return await resolve_reference_location(location_query)


async def run_search_journey_tool(question: str) -> dict[str, Any]:
    """Execute the full deterministic AI Search Journey workflow for a local search question.

    Runs structured intent extraction, reference location resolution, query fan-out,
    Google Places retrieval, Google Search web grounding, evidence aggregation,
    deterministic constraint evaluation, explainable ranking, static map preview,
    and grounded final recommendation synthesis.

    Args:
        question: The user's natural language local discovery or comparison request.

    Returns:
        Dictionary containing parsed intent, fan-out tasks, top ranked candidates with
        deterministic scores and constraint statuses, evidence citations, and the grounded
        recommendation summary.
    """
    from ai_search_journey.adk.agent import SearchJourneyAgent, _sync_runtime_environment

    _sync_runtime_environment()
    orchestrator = SearchJourneyAgent()
    result = await orchestrator.run(question.strip())

    top_ranked_summary: list[dict[str, Any]] = []
    for rc in result.ranking[:3]:
        top_ranked_summary.append(
            {
                "rank": rc.rank,
                "name": rc.candidate.name,
                "score": round(rc.score, 2),
                "distance_miles": rc.distance_miles,
                "rating": rc.candidate.rating,
                "user_rating_count": rc.candidate.user_rating_count,
                "address": rc.candidate.formatted_address,
                "google_maps_url": rc.candidate.google_maps_url,
                "constraints": [
                    {
                        "constraint": cr.constraint,
                        "status": cr.status.value,
                        "explanation": cr.explanation,
                    }
                    for cr in rc.constraint_results
                ],
            }
        )

    citations: list[dict[str, Optional[str]]] = []
    seen_urls: set[str] = set()
    for sr in result.search_results:
        for src in sr.sources:
            if src.url and src.url not in seen_urls:
                seen_urls.add(src.url)
                citations.append({"title": src.title, "url": src.url})

    answer_payload: Optional[dict[str, Any]] = None
    if result.answer is not None:
        answer_payload = {
            "summary": result.answer.summary,
            "recommendations": [rec.model_dump() for rec in result.answer.recommendations],
            "caveats": result.answer.caveats,
            "citations": result.answer.citations,
        }

    return {
        "question": result.question,
        "intent": result.intent.model_dump(mode="json"),
        "reference_location": (
            result.reference_location.model_dump(mode="json")
            if result.reference_location
            else None
        ),
        "fanout_queries": [fq.model_dump(mode="json") for fq in result.fanout],
        "total_unique_candidates": len(result.candidates),
        "top_ranked_candidates": top_ranked_summary,
        "web_citations": citations[:15],
        "static_map_display_url": (
            result.static_map.redacted_url if result.static_map else None
        ),
        "grounded_answer": answer_payload,
    }
