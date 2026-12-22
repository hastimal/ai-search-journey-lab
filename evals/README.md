# Search Journey Regression Dataset

`search_journeys.v1.json` holds representative local-discovery prompts. Each prompt comes with the
**structural properties** a correct journey should have. The dataset catches regressions in
intent extraction, constraint handling, fan-out, evidence coverage, ranking, and citations. It
**never** requires exact LLM wording to match.

Metric definitions are in [`docs/evaluation.md`](../docs/evaluation.md).

```
evals/
├── search_journeys.v1.json   # the dataset (version controlled, schema-validated)
└── fixtures/                 # recorded journeys for the offline subset
```

## Two ways to run

| Mode | Command | Cases | Needs keys | Where it runs |
|---|---|---|---|---|
| Offline | `ai-search-journey-lab eval` | cases with a `fixture` | no | CI, through `pytest tests/test_regression_dataset.py` |
| Live | `ai-search-journey-lab eval --live` | all cases | yes | your machine |

Offline cases play the recorded fixture back through the real deterministic stages
(normalize, evidence aggregation, constraint evaluation, ranking). The result is deterministic,
so CI can check exact statuses and orderings. Live runs exercise Gemini intent extraction,
fan-out, and answer synthesis. Results vary between live runs, so live checks are deliberately
loose.

## Case format

```jsonc
{
  "id": "healthcare-baltimore-primary-care",   // unique, lowercase-kebab-case
  "category": "healthcare",                     // see categories below
  "query": "Find a primary care clinic near ...",
  "description": "Why this case exists.",       // optional
  "tags": ["provider", "weekend"],               // optional, free-form
  "top_n": 3,                                    // optional, default 3
  "fixture": "fixtures/healthcare_baltimore_primary_care.json",  // optional: enables offline
  "expected": { ... },          // checked in BOTH live and offline runs
  "fixture_expected": { ... }   // checked ONLY when replaying the fixture
}
```

Categories: `coffee_restaurant`, `healthcare`, `university_area`, `local_service`,
`multi_constraint`, `hours`, `rating_review`, `distance`.

Unknown keys are rejected, so a typo fails validation instead of being silently ignored.

### Expectation blocks

Every block is optional. Text matching is **case-insensitive substring, any keyword wins**. For
example, `"category_any_of": ["coffee", "cafe"]` accepts both `"Coffee Shop"` and `"Internet Cafe"`.
Accents are not normalized, so list variants like `"café"` explicitly if they matter.

| Block | Keys |
|---|---|
| `intent` | `intent_types_include`, `intent_types_exclude`, `category_any_of`, `reference_location_any_of`, `group_size`, `open_after` / `open_before` (24h `HH:MM`), `requested_result_count`, `hard_constraints_mention` and `preferences_mention`. For the last two, each inner list is one keyword group, and some extracted constraint must match the group. |
| `fanout` | `min_tasks`, `max_tasks`, `tools_required` (`google_places`, `google_search`) |
| `constraints` | a list of `{place_id, constraint_contains, status}` with status `supported`, `unknown`, or `not_satisfied` |
| `ranking` | `min_results`, `top1_no_hard_failures`, `top1_any_of`, `top_n_include`, `top_n_exclude`, `ordered_before` (pairs `[above, below]` of place IDs) |
| `answer` | `required`, `min_citations`, `recommendations_match_ranking` |
| `metrics` | `{metric_name: {"min_value": x}}` or `{"max_value": x}`. See `docs/evaluation.md`. |

**Rule of thumb:** anything that names a `place_id` belongs in `fixture_expected`, because live
runs return different places.

## Adding a case

1. **Pick a category** and write a realistic query. Prefer queries that stress one behaviour,
   such as an hours edge case, a negated claim, or an equal-rating tie broken by distance.
2. **Add the case** to `search_journeys.v1.json` with an `id`, `category`, `query` and an
   `expected` block. Only assert properties that any correct run would have. Never assert
   answer text, scores, or exact constraint wording.
3. **(Recommended) Add a fixture** to make the case run in CI:
   - Create `fixtures/<case_id_with_underscores>.json` containing `question` (identical to the
     case `query`), `intent`, `fanout`, `reference_location`, `places_results` (one entry per
     Places task, with candidates **in retrieval order**; positions are assigned automatically),
     `search_results`, and optionally `"template_answer": true`.
   - You can record one from a live run: serialize the `JourneyResult` from
     `SearchJourneyAgent().run(query)` and copy its `intent`, `fanout`, `reference_location`,
     `candidates`, and `search_results` fields. Or write a small synthetic one by hand, as the
     existing fixtures do.
   - Use fake, clearly synthetic place IDs (`cof-halcyon`, `rx-lamar-24`). **Do not commit API
     keys, real personal data, or full API payloads.**
   - Add `fixture_expected` checks that pin the behaviour you care about.
4. **Run it:**
   ```bash
   ai-search-journey-lab eval --case <your-case-id>
   python -m pytest tests/test_regression_dataset.py -v
   ```
   If a check fails, decide whether the **pipeline** is wrong (open an issue) or the
   **expectation** is wrong (fix the case). Don't record a known bug as expected behaviour.

## Versioning

The file name carries the major version (`v1`), and `version` inside the file follows semver:

- **patch:** fix a wrong expectation;
- **minor:** add cases;
- **major:** change the schema or remove or rename cases. Create `search_journeys.v2.json` and
  keep v1 until nothing depends on it.
