"""Deterministic quality metrics computed from a completed JourneyResult.

Every metric is a pure function of its inputs: no LLM calls, no network access, no Streamlit.
Metrics are computed over the top-N ranked candidates (the ones a user actually sees), except
where noted. See docs/evaluation.md for the full definitions.
"""

from itertools import combinations
from typing import Optional
from urllib.parse import urlparse

from ai_search_journey.evaluation.models import MetricResult, MetricStatus
from ai_search_journey.evidence import calculate_evidence_coverage
from ai_search_journey.models import (
    CandidateEvidence,
    ConstraintStatus,
    EvidenceSource,
    JourneyResult,
    RankedCandidate,
)

CONSTRAINT_COVERAGE = "constraint_coverage"
HARD_CONSTRAINT_SUPPORT = "hard_constraint_support"
EVIDENCE_COVERAGE = "evidence_coverage"
CITATION_COVERAGE = "citation_coverage"
SOURCE_DIVERSITY = "source_diversity"
RANK_MOVEMENT = "rank_movement"
UNSUPPORTED_CLAIM_RATE = "unsupported_claim_rate"
RECOMMENDATION_STABILITY = "recommendation_stability"

# Gemini grounding returns redirect URLs on this host; the real publisher is in the source title.
_GROUNDING_REDIRECT_HOST = "vertexaisearch.cloud.google.com"


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4)


def _top(result: JourneyResult, top_n: int) -> list[RankedCandidate]:
    return result.ranking[:top_n]


def _evidence_for(result: JourneyResult, place_id: str) -> Optional[CandidateEvidence]:
    if result.evidence_result is None:
        return None
    return next(
        (ce for ce in result.evidence_result.candidates if ce.candidate.place_id == place_id),
        None,
    )


def _is_preference(constraint_name: str) -> bool:
    return "(preference)" in constraint_name.lower()


def source_domain(url: Optional[str], title: Optional[str] = None) -> Optional[str]:
    """Resolve the publisher domain of a source, unwrapping Gemini grounding redirects."""
    host = (urlparse(url).hostname or "") if url else ""
    if (not host or host.endswith(_GROUNDING_REDIRECT_HOST)) and title:
        candidate = title.strip().lower()
        if "." in candidate and " " not in candidate:
            host = candidate
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    return host or None


def constraint_coverage(result: JourneyResult, top_n: int = 3) -> MetricResult:
    """Share of (candidate x constraint) cells in the top-N that were resolved.

    A cell is resolved when its status is SUPPORTED or NOT_SATISFIED. UNKNOWN cells count
    against coverage: the system could not verify the constraint either way.
    """
    counts = {s: 0 for s in ConstraintStatus}
    hard_counts = {s: 0 for s in ConstraintStatus}
    for rc in _top(result, top_n):
        for cr in rc.constraint_results:
            counts[cr.status] += 1
            if not _is_preference(cr.constraint):
                hard_counts[cr.status] += 1

    total = sum(counts.values())
    details = {
        "supported": counts[ConstraintStatus.SUPPORTED],
        "not_satisfied": counts[ConstraintStatus.NOT_SATISFIED],
        "unknown": counts[ConstraintStatus.UNKNOWN],
        "hard_supported": hard_counts[ConstraintStatus.SUPPORTED],
        "hard_not_satisfied": hard_counts[ConstraintStatus.NOT_SATISFIED],
        "hard_unknown": hard_counts[ConstraintStatus.UNKNOWN],
    }
    if total == 0:
        return MetricResult(
            name=CONSTRAINT_COVERAGE,
            status=MetricStatus.NOT_APPLICABLE,
            description="No constraints were evaluated for the top-N candidates.",
            details=details,
        )
    resolved = counts[ConstraintStatus.SUPPORTED] + counts[ConstraintStatus.NOT_SATISFIED]
    return MetricResult(
        name=CONSTRAINT_COVERAGE,
        value=_ratio(resolved, total),
        numerator=resolved,
        denominator=total,
        description="Resolved (SUPPORTED or NOT_SATISFIED) constraint cells / all cells in top-N.",
        details=details,
    )


def hard_constraint_support(result: JourneyResult, top_n: int = 3) -> MetricResult:
    """Share of hard-constraint cells in the top-N that are SUPPORTED."""
    supported = 0
    total = 0
    for rc in _top(result, top_n):
        for cr in rc.constraint_results:
            if _is_preference(cr.constraint):
                continue
            total += 1
            if cr.status == ConstraintStatus.SUPPORTED:
                supported += 1
    if total == 0:
        return MetricResult(
            name=HARD_CONSTRAINT_SUPPORT,
            status=MetricStatus.NOT_APPLICABLE,
            description="No hard constraints were evaluated for the top-N candidates.",
        )
    return MetricResult(
        name=HARD_CONSTRAINT_SUPPORT,
        value=_ratio(supported, total),
        numerator=supported,
        denominator=total,
        description="SUPPORTED hard-constraint cells / all hard-constraint cells in top-N.",
    )


def evidence_coverage(result: JourneyResult, top_n: int = 3) -> MetricResult:
    """Mean evidence-domain coverage of the top-N candidates, plus multi-source coverage.

    Per-candidate coverage uses the pipeline's own definition (address, coordinates, rating,
    opening hours, search grounding: 5 domains). ``details.multi_source_ratio`` reports the
    share of top-N candidates backed by both Google Places and Google Search evidence.
    """
    per_candidate: dict[str, float] = {}
    multi_source = 0
    for rc in _top(result, top_n):
        ce = _evidence_for(result, rc.candidate.place_id)
        if ce is None:
            per_candidate[rc.candidate.name] = 0.0
            continue
        per_candidate[rc.candidate.name] = calculate_evidence_coverage(ce)
        if ce.structured_evidence and ce.search_evidence:
            multi_source += 1

    if not per_candidate:
        return MetricResult(
            name=EVIDENCE_COVERAGE,
            status=MetricStatus.NOT_APPLICABLE,
            description="No ranked candidates to evaluate.",
        )
    count = len(per_candidate)
    return MetricResult(
        name=EVIDENCE_COVERAGE,
        value=round(sum(per_candidate.values()) / count, 4),
        description="Mean per-candidate evidence-domain coverage across top-N.",
        details={
            "per_candidate": per_candidate,
            "multi_source_candidates": multi_source,
            "multi_source_ratio": _ratio(multi_source, count),
        },
    )


def citation_coverage(result: JourneyResult, top_n: int = 3) -> MetricResult:
    """Share of Google Search claims attached to top-N candidates that carry a citation."""
    cited = 0
    total = 0
    for rc in _top(result, top_n):
        ce = _evidence_for(result, rc.candidate.place_id)
        if ce is None:
            continue
        for ev in ce.search_evidence:
            total += 1
            if ev.source_url or ev.source_title or ev.source_indices:
                cited += 1
    if total == 0:
        return MetricResult(
            name=CITATION_COVERAGE,
            status=MetricStatus.NOT_APPLICABLE,
            description="No Google Search claims were attached to the top-N candidates.",
        )
    return MetricResult(
        name=CITATION_COVERAGE,
        value=_ratio(cited, total),
        numerator=cited,
        denominator=total,
        description="Search claims with a source URL/title/index / all search claims in top-N.",
    )


def source_diversity(result: JourneyResult, top_n: int = 3) -> MetricResult:
    """Number of distinct web publisher domains backing top-N candidates.

    Scope: counts domains of Google Search evidence attached to the top-N candidates.
    Google Places is reported separately in ``details.source_types`` because it is a single
    structured provider rather than an independent publisher.
    """
    domains: set[str] = set()
    source_types: set[str] = set()
    cited_claims = 0
    for rc in _top(result, top_n):
        ce = _evidence_for(result, rc.candidate.place_id)
        if ce is None:
            continue
        if ce.structured_evidence:
            source_types.add(EvidenceSource.GOOGLE_PLACES.value)
        for ev in ce.search_evidence:
            source_types.add(EvidenceSource.GOOGLE_SEARCH.value)
            domain = source_domain(ev.source_url, ev.source_title)
            if domain:
                domains.add(domain)
                cited_claims += 1

    if not source_types:
        return MetricResult(
            name=SOURCE_DIVERSITY,
            status=MetricStatus.NOT_APPLICABLE,
            description="No evidence attached to the top-N candidates.",
        )
    return MetricResult(
        name=SOURCE_DIVERSITY,
        value=float(len(domains)),
        description="Distinct web publisher domains in top-N search evidence.",
        details={
            "domains": sorted(domains),
            "source_types": sorted(source_types),
            "domain_claims": cited_claims,
        },
    )


def rank_movement(result: JourneyResult, top_n: int = 3) -> MetricResult:
    """Mean absolute movement from Places retrieval position to final rank in top-N.

    Informational by default: movement is expected (that is the point of evidence-based
    re-ranking), but sudden changes across runs are a useful regression signal.
    """
    moves: dict[str, int] = {}
    for rc in _top(result, top_n):
        if rc.rank_movement is not None:
            moves[rc.candidate.name] = rc.rank_movement
    if not moves:
        return MetricResult(
            name=RANK_MOVEMENT,
            status=MetricStatus.NOT_APPLICABLE,
            description="No top-N candidate has a recorded Places retrieval position.",
        )
    return MetricResult(
        name=RANK_MOVEMENT,
        value=round(sum(abs(m) for m in moves.values()) / len(moves), 4),
        description="Mean |retrieval position - final rank| across top-N.",
        details={
            "per_candidate": moves,
            "promoted": sum(1 for m in moves.values() if m > 0),
            "demoted": sum(1 for m in moves.values() if m < 0),
        },
    )


def _traceable_urls(result: JourneyResult) -> set[str]:
    urls: set[str] = set()
    for sr in result.search_results:
        urls.update(s.url for s in sr.sources)
    for c in result.candidates:
        if c.google_maps_url:
            urls.add(c.google_maps_url)
        if c.website_url:
            urls.add(c.website_url)
    for rc in result.ranking:
        for cr in rc.constraint_results:
            urls.update(s.source_url for s in cr.supporting_evidence if s.source_url)
    if result.evidence_result is not None:
        for ce in result.evidence_result.candidates:
            for ev in [*ce.structured_evidence, *ce.search_evidence]:
                if ev.source_url:
                    urls.add(ev.source_url)
    return urls


def unsupported_claim_rate(result: JourneyResult, top_n: int = 3) -> MetricResult:
    """Share of measurable answer claims that cannot be traced to retrieved evidence.

    Measurable claims (lower is better):
    - each recommendation: unsupported if its candidate is not in the deterministic top-N,
      or if it lists no evidence sources;
    - each answer citation URL: unsupported if it was never retrieved during the journey.

    Free-text sentences inside summaries are not scored; doing so needs an LLM judge.
    """
    answer = result.answer
    if answer is None:
        return MetricResult(
            name=UNSUPPORTED_CLAIM_RATE,
            status=MetricStatus.NOT_APPLICABLE,
            description="No grounded answer was produced.",
        )

    top_names = {rc.candidate.name.strip().lower() for rc in _top(result, top_n)}
    known_urls = _traceable_urls(result)
    unsupported: list[str] = []
    total = 0

    for rec in answer.recommendations:
        total += 1
        if rec.candidate_name.strip().lower() not in top_names:
            unsupported.append(f"recommendation not in top-{top_n}: {rec.candidate_name}")
        elif not rec.evidence_sources:
            unsupported.append(f"recommendation without evidence sources: {rec.candidate_name}")

    for url in answer.citations:
        total += 1
        if url not in known_urls:
            unsupported.append(f"citation not retrieved during journey: {url}")

    if total == 0:
        return MetricResult(
            name=UNSUPPORTED_CLAIM_RATE,
            status=MetricStatus.NOT_APPLICABLE,
            description="Answer has no recommendations or citations to check.",
        )
    return MetricResult(
        name=UNSUPPORTED_CLAIM_RATE,
        value=_ratio(len(unsupported), total),
        numerator=len(unsupported),
        denominator=total,
        description="Untraceable recommendations + citations / all recommendations + citations.",
        details={"unsupported": unsupported},
    )


def recommendation_stability(results: list[JourneyResult], top_n: int = 3) -> MetricResult:
    """Agreement of top-N recommendations across repeated runs of the same question.

    Value is the mean pairwise Jaccard similarity of top-N place-ID sets (1.0 = identical sets).
    ``details.top1_agreement`` is the share of run pairs that agree on the #1 recommendation.
    """
    if len(results) < 2:
        return MetricResult(
            name=RECOMMENDATION_STABILITY,
            status=MetricStatus.NOT_APPLICABLE,
            description="Stability needs at least two runs of the same question.",
        )
    top_sets = [[rc.candidate.place_id for rc in _top(r, top_n)] for r in results]
    jaccards: list[float] = []
    top1_agree = 0
    pairs = list(combinations(top_sets, 2))
    for a, b in pairs:
        sa, sb = set(a), set(b)
        union = sa | sb
        jaccards.append(len(sa & sb) / len(union) if union else 1.0)
        if a[:1] == b[:1]:
            top1_agree += 1
    return MetricResult(
        name=RECOMMENDATION_STABILITY,
        value=round(sum(jaccards) / len(jaccards), 4),
        description="Mean pairwise Jaccard similarity of top-N place IDs across runs.",
        details={
            "runs": len(results),
            "top1_agreement": _ratio(top1_agree, len(pairs)),
        },
    )


SINGLE_RUN_METRICS = (
    constraint_coverage,
    hard_constraint_support,
    evidence_coverage,
    citation_coverage,
    source_diversity,
    rank_movement,
    unsupported_claim_rate,
)
