# Changelog

All notable changes to **AI Search Journey Lab** (`ai-search-journey-lab`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- **First-class CLI (`ai-search-journey-lab`):**
  - New `run` command (primary way to launch the Journey Inspector; `ui` kept as an alias), `demo` command that runs a full search journey in the terminal with live step progress and a compact summary (`--list`, `-q/--question`, `--json`), and `version` command.
  - Styled, dependency-free terminal output (welcome box, status lines, colors) that respects `NO_COLOR`/`FORCE_COLOR` and falls back to ASCII on non-Unicode output.
  - Styled root `--help` with commands, options, and examples; unknown commands exit with code 2 and a "Did you mean …?" suggestion; API failures are reported without tracebacks and with actionable hints.
  - `doctor` report restyled to match.
  - Demo questions moved to the Streamlit-free `ai_search_journey.presets` module (still importable from `ai_search_journey.app`).
  - CLI guide in `docs/cli.md`.
- **Search Journey Evaluation Framework (`ai_search_journey.evaluation`):**
  - Versioned, machine-readable result schema (`EvaluationResult`, `EvaluationReport`, `MetricResult`, `CheckResult`) with JSON and human-readable rendering.
  - Deterministic metrics: constraint coverage, hard-constraint support, evidence coverage (incl. multi-source ratio), citation coverage, source diversity (unwraps grounding redirect URLs to publisher domains), rank movement, unsupported-claim rate, and multi-run recommendation stability.
  - Offline fixture replay (`JourneyFixture`, `build_offline_journey`) through the real normalize → evidence → constraints → ranking stages, plus a deterministic template answer.
  - `ai-search-journey-lab eval` CLI subcommand (offline by default, `--live`, `--case`, `--json`).
  - Metric definitions documented in `docs/evaluation.md`.
- **Search Journey Regression Dataset (`evals/search_journeys.v1.json`):**
  - 23 representative queries across 8 categories (coffee/restaurant, healthcare, university area, local service, multi-constraint, hours, rating/review, distance) with structural, wording-independent expectations.
  - 6 fixture-backed cases replayed deterministically in CI via `tests/test_regression_dataset.py`.
  - Contributor guide for adding cases in `evals/README.md`.

## [2.0.1] — PyPI README Image Rendering Fix (2026-12-10)

### Fixed
- **PyPI Project Description Images & Links:**
  - Added a curated, lightweight set of screenshots and architecture visuals under `docs/images/` (`architecture-overview.png`, `streamlit-search-journey-ui.png`, `grafana-observability-dashboard.png`, and `adk-visibility-agent-ui.png`).
  - Replaced all relative `README.md` image and documentation paths with absolute HTTPS GitHub raw/blob URLs and descriptive alt text so images and links render cleanly on both GitHub and PyPI.

## [2.0.0] — Initial PyPI Release (2026-12-10)

### Added
- **PyPI Package & CLI Entry Point (`ai-search-journey-lab`):**
  - Modern PEP 621 `pyproject.toml` packaging with SPDX license metadata (`Apache-2.0`), `py.typed` marker, bundled lightweight UI branding assets, and strict `MANIFEST.in` security exclusions (excluding `.env`, API keys, SQLite databases, tests, scripts, and Docker runtime files).
  - Installed console script `ai-search-journey-lab` (`python -m ai_search_journey`) supporting:
    - `ai-search-journey-lab info` — prints launch commands and local endpoints for Streamlit, Observability (Grafana, Prometheus, Tempo), and ADK Web UI.
    - `ai-search-journey-lab ui` (or default invocation) — launches the local Streamlit Search Journey Inspector (`http://localhost:8502`).
    - `ai-search-journey-lab adk-web` — launches the Google ADK Web UI (`http://127.0.0.1:8000`).
    - `ai-search-journey-lab observability [info|up|down|status]` — manages or prints setup instructions for the Docker Compose observability stack.
- **Google ADK Web `root_agent` Compatibility:**
  - Exposed a valid Google ADK `Agent` (`BaseAgent`) instance named `root_agent` on `ai_search_journey.adk` and `ai_search_journey.adk.agent` wired to `run_search_journey_tool` and configured Gemini credentials/models.
  - Preserved OpenTelemetry `TracerProvider` interoperability when running inside `adk web` so both ADK spans and `journey.*` spans are recorded together.
- **GDG Hudson Valley / Beacon Demo Preset:**
  - Added optional selectable preset `Coffee Shop @ Beacon, NY (Hudson Valley Demo)` while keeping `Coffee Shop @ Geekdom` as the unchanged default query.
- **CI/CD & OIDC PyPI Trusted Publishing:**
  - `.github/workflows/ci.yml` for Ruff linting, strict `mypy` type checking, `pytest`, wheel/sdist build, `twine check --strict`, archive secret/file audit, and clean-virtualenv CLI smoke tests.
  - `.github/workflows/workflow.yml` for tag-triggered (`v*.*.*`) PyPI releases using keyless OIDC Trusted Publishing (`pypa/gh-action-pypi-publish@release/v1`) with PEP 740 build attestations and zero stored PyPI API tokens.
- **Capabilities Included in `2.0.0`:**
  - **V1 Search to Decision:** Structured intent extraction, dynamic query fan-out, Google Places API (New) retrieval, Gemini + Google Search Grounding, candidate deduplication, multi-source evidence aggregation, deterministic constraint evaluation (`SUPPORTED` / `UNKNOWN` / `NOT_SATISFIED`), explainable scoring, static map preview, and grounded final recommendations.
  - **V2 Journey Analysis:** Candidate retrieval provenance, additive score breakdowns, and rank movement ($\Delta$) explanations.
  - **V3 AI Visibility:** Brand presence, narrative mention rate, recommendation rate, owned citation authority, and Share of Voice with local SQLite (`.data/visibility_history.db`) and optional BigQuery (`ai_search_journey_v3`) persistence.
  - **V4 AI Visibility Agent:** Read-only conversational analytics agent powered by Google ADK and Model Context Protocol (MCP).
  - **V5 Observability & AgentOps:** In-memory OpenTelemetry span store with secret redaction plus optional OTLP export to Grafana, Tempo, and Prometheus.
