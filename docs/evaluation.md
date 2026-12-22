# Search Journey Evaluation Framework

The evaluation framework measures the **quality and stability** of a Search Journey run, beyond
whether the request technically succeeded. It lives in `ai_search_journey.evaluation`, is pure
Python (no Streamlit, no LLM calls, no network), and works on any `JourneyResult`, whether it
came from a live run or from an offline fixture replay.

- **Metric definitions:** this page.
- **Regression dataset format and how to add cases:** [`evals/README.md`](../evals/README.md).

## Quick start

```bash
# Offline, deterministic subset (what CI runs). No API keys needed.
ai-search-journey-lab eval

# Machine-readable output
ai-search-journey-lab eval --json report.json   # text to stdout + JSON file
ai-search-journey-lab eval --json -             # JSON only, to stdout

# Every case against live Gemini / Google APIs (needs GEMINI_API_KEY and GOOGLE_MAPS_API_KEY)
ai-search-journey-lab eval --live
ai-search-journey-lab eval --live --case coffee-beacon-ny-wifi-group
```

The command exits `0` when every evaluated case passes, `1` when any case fails, and `2` when
the dataset file is missing. Run it from the repository root. The default dataset path is
`evals/search_journeys.v1.json`.

From Python:

```python
from ai_search_journey.evaluation import (
    MetricThreshold, evaluate_journey, format_result, to_json,
)

result = await SearchJourneyAgent().run("Find a quiet coffee shop near ...")
evaluation = evaluate_journey(
    result,
    top_n=3,
    thresholds={"citation_coverage": MetricThreshold(min_value=0.8)},
)
print(format_result(evaluation))   # human-readable
print(to_json(evaluation))         # machine-readable
```

## Metrics

All single-run metrics look only at the **top-N ranked candidates** (default `top_n=3`), because
those are the ones a user sees. A metric is `not_applicable` when the journey has nothing to
measure, for example `citation_coverage` on a Places-only journey. A `not_applicable` metric
never fails a case, even when it has a threshold.

| Metric | Value | Better | Definition |
|---|---|---|---|
| `constraint_coverage` | 0–1 | higher | Resolved constraint cells / all constraint cells. A cell is one (candidate, constraint) pair. It is *resolved* when its status is `SUPPORTED` or `NOT_SATISFIED`. `UNKNOWN` cells count against coverage. `details` breaks the counts down by status, for hard constraints and for all constraints. |
| `hard_constraint_support` | 0–1 | higher | `SUPPORTED` hard-constraint cells / all hard-constraint cells. Preferences are excluded. Shows whether the recommended places actually meet the must-haves. |
| `evidence_coverage` | 0–1 | higher | Mean per-candidate evidence-domain coverage, using the pipeline's own definition: address, coordinates, rating, opening hours, and search grounding. That makes 5 domains. `details.multi_source_ratio` is the share of candidates backed by **both** Google Places and Google Search evidence. |
| `citation_coverage` | 0–1 | higher | Google Search claims attached to top-N candidates that carry a source URL, title, or grounding index, divided by all such claims. |
| `source_diversity` | count | higher | Distinct web publisher domains behind the top-N candidates' search evidence. Gemini grounding returns `vertexaisearch.cloud.google.com` redirect URLs, so the publisher domain is read from the source title (for example `yelp.com`) when the URL is a redirect. **Scope:** Google Places is a single structured provider, so it is reported in `details.source_types` and not counted as a domain. |
| `rank_movement` | positions | — | Mean of `abs(Places retrieval position - final rank)`. Informational: movement is the purpose of evidence-based re-ranking. Watch for sudden changes between versions. |
| `unsupported_claim_rate` | 0–1 | lower | The share of *measurable* answer claims that cannot be traced to retrieved evidence. A recommendation is unsupported if its candidate is not in the deterministic top-N, or if it lists no evidence sources. An answer citation is unsupported if its URL was never retrieved during the journey. **Scope:** free-text sentences inside summaries are not scored, because that needs an LLM judge. |
| `recommendation_stability` | 0–1 | higher | Multi-run metric (`recommendation_stability(results)`). It is the mean pairwise Jaccard similarity of the top-N place-ID sets across repeated runs of the same question. `details.top1_agreement` is the share of run pairs that agree on the #1 pick. It is `not_applicable` with fewer than two runs. |

Metric statuses:

| Status | Meaning |
|---|---|
| `pass` / `fail` | A threshold was configured and the value is inside or outside it. |
| `info` | The value was computed and no threshold was configured. |
| `not_applicable` | There is nothing to measure for this journey. |

## Result schema

`EvaluationResult` (one journey) and `EvaluationReport` (many journeys) are Pydantic models. They
serialize to JSON with `to_json()` and load back with `model_validate`. The schema is versioned
by `schema_version`, currently `1.0`.

```json
{
  "schema_version": "1.0",
  "case_id": "coffee-geekdom-group-evening",
  "category": "coffee_restaurant",
  "question": "Find a coffee shop near Geekdom ...",
  "top_n": 3,
  "metrics": [
    {
      "name": "citation_coverage",
      "value": 1.0,
      "status": "pass",
      "numerator": 4,
      "denominator": 4,
      "threshold": {"min_value": 1.0, "max_value": null},
      "description": "Search claims with a source URL/title/index / all search claims in top-N.",
      "details": {}
    }
  ],
  "checks": [
    {"name": "intent.open_after", "passed": true, "expected": "20:00", "actual": "20:00", "message": "ok"}
  ],
  "error": null,
  "passed": true
}
```

`passed` is `false` when any metric has status `fail`, any check fails, or `error` is set. An
error is recorded, for example, when a live run raises an exception. An `EvaluationReport` adds
`dataset_id`, `total`, `passed_count`, and `passed`.

## Fixture-based tests

`JourneyFixture` stores what the non-deterministic stages produced: intent, fan-out, Places
results, Search grounding results, and optionally an answer. `build_offline_journey()` plays a
fixture back through the **real** deterministic stages:

```
normalize_candidates -> aggregate_evidence -> evaluate_constraints -> rank_candidates
```

The result is a full `JourneyResult` built with no API keys. With `"template_answer": true`, a
deterministic stand-in answer is built from the ranking, so answer and citation metrics can be
exercised offline too. See `tests/test_evaluation_framework.py` and
`tests/test_regression_dataset.py` for examples.
