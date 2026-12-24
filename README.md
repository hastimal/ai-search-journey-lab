# AI Search Journey Lab

[![PyPI version](https://img.shields.io/pypi/v/ai-search-journey-lab?color=blue&label=PyPI)](https://pypi.org/project/ai-search-journey-lab/)
[![Python 3.12+](https://img.shields.io/pypi/pyversions/ai-search-journey-lab)](https://pypi.org/project/ai-search-journey-lab/)
[![CI](https://github.com/hastimal/ai-search-journey-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/hastimal/ai-search-journey-lab/actions/workflows/ci.yml)
[![Publish to PyPI](https://github.com/hastimal/ai-search-journey-lab/actions/workflows/workflow.yml/badge.svg)](https://github.com/hastimal/ai-search-journey-lab/actions/workflows/workflow.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-green.svg)](https://github.com/hastimal/ai-search-journey-lab/blob/main/LICENSE)
[![GitHub Repository](https://img.shields.io/badge/GitHub-hastimal%2Fai--search--journey--lab-181717?logo=github)](https://github.com/hastimal/ai-search-journey-lab)

> A transparent, observable reference implementation for understanding how an AI-powered search journey moves from **user intent → query fan-out → multi-source retrieval → web grounding → evidence aggregation → deterministic constraint evaluation → explainable ranking → grounded recommendations**, with **AI Visibility analytics (V3/V4)**, **Google ADK + MCP**, and **OpenTelemetry / AgentOps observability (V5)**.

---

## Quick Start (`pip install` / `uvx`)

### Prerequisites
- **Python 3.12+**
- **API Keys** (exported in your shell or placed in a local `.env` file):
  - `GEMINI_API_KEY` — Gemini API key (Google AI Studio / Google GenAI)
  - `GOOGLE_MAPS_API_KEY` — Google Maps Platform key with **Places API (New)** and **Maps Static API** enabled
- **Docker & Docker Compose** *(optional)* — only needed if you want to run the local Grafana, Prometheus, and Tempo observability stack alongside in-memory OpenTelemetry.

### 1. Install or Run Instantly from PyPI

```bash
# Install into a virtual environment
pip install ai-search-journey-lab

# Optional BigQuery cloud-history support
pip install "ai-search-journey-lab[bigquery]"
```

Configure your API keys:

```bash
export GEMINI_API_KEY="your_gemini_api_key"
export GOOGLE_MAPS_API_KEY="your_google_maps_api_key"
```

Launch with the installed CLI (or directly via `uvx` with zero global install):

```bash
# Check your Python, dependencies, API keys, Docker, and ports
ai-search-journey-lab doctor

# Run a sample search journey right in the terminal
ai-search-journey-lab demo
ai-search-journey-lab demo --list                              # see all demo presets
ai-search-journey-lab demo -q "late-night cafe near Times Square"

# Launch the Streamlit Search Journey Inspector UI (http://localhost:8502)
ai-search-journey-lab run
# or with uvx (zero install):
uvx ai-search-journey-lab run

# Launch the interactive Google ADK Web UI (http://127.0.0.1:8000)
ai-search-journey-lab adk-web

# Local URLs, getting-started tips, and version info
ai-search-journey-lab info
ai-search-journey-lab version

# All commands (and `<command> --help` for each one)
ai-search-journey-lab --help
```

`ai-search-journey-lab ui` still works as an alias of `run`. See the [CLI guide](https://github.com/hastimal/ai-search-journey-lab/blob/main/docs/cli.md) for every command, option, and exit code.

### 2. Local Service URLs

| Service | Local URL | How to Start / Notes |
| :--- | :--- | :--- |
| **Streamlit Journey Inspector (V1–V5)** | http://localhost:8502 | `ai-search-journey-lab run` (or `python scripts/run_app_locally.py`) |
| **Google ADK Web UI (`root_agent`)** | http://127.0.0.1:8000 | `ai-search-journey-lab adk-web` (or `uv run adk web .`) |
| **Grafana UI** | http://localhost:3000 | `docker compose -f docker-compose.observability.yml up -d` |
| **Grafana AgentOps Dashboard** | http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview | Auto-provisioned V1–V4 AgentOps overview |
| **Grafana Tempo Explore** | http://localhost:3000/explore | Distributed OpenTelemetry trace waterfalls |
| **Prometheus UI** | http://localhost:9090 | Stage request rates, latency histograms & error counters |
| **OTLP HTTP Collector** | `http://localhost:4318` | Set `OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:4318"` |

---

> **v3.0.0 Focus — AI Visibility & Search Journey Optimization (SJO)**
> How does a local business transition from its initial **Places retrieval position** to its **final AI recommendation rank**? SJO bridges retrieval provenance with deterministic constraint evaluation, evidence coverage, transparent score breakdowns, explainable rank movement ($\Delta$), and **V3 AI Visibility analytics** (Share of Voice, brand presence, narrative mention rate, and owned citation authority).
>
> **Important Architectural Scope:**
> - **Local / Public Demos:** Run strictly in-memory (`Session only`) with zero database dependencies.
> - **Optional BigQuery History:** Historical analysis and cross-run trends can be activated by configuring Google Cloud BigQuery.
> - **Educational Reference Implementation:** Uses public Google developer technologies (Gemini API via Google GenAI SDK, Google Places API (New), Google Search Grounding, Google Maps Static API, and Google Cloud Run) to demonstrate observable, multi-step search-agent design patterns.
> - **Disclaimer:** This project does **not** recreate proprietary Google Search backend systems, Google AI Overviews, or Google AI Mode.

---

## 1. Overview

Traditional search systems map keyword queries directly to ranked lists of links:

```text
User Query ──▶ Index Lookup ──▶ Ranked Links
```

Modern AI-assisted search and discovery pipelines transform unstructured, constraint-rich natural language questions into orchestrated, multi-step search journeys:

```text
User Intent ──▶ Query Fan-Out ──▶ Multi-Source Retrieval ──▶ Grounded Evidence ──▶ Deterministic Constraints ──▶ Ranking ──▶ Grounded Recommendations
```

### Core Design Philosophy

> **"Agents reason; tools retrieve; deterministic code evaluates; evidence justifies."**

- **Gemini** analyzes user questions, parses multi-label intent, generates query fan-outs, and explains the top results.
- **Google Places API (New)** retrieves structured local entity data (names, coordinates, operating hours, ratings, types, Google Maps URLs) with full retrieval provenance.
- **Google Search Grounding** gathers real-time, qualitative web evidence, source domains, and citations.
- **Deterministic Python** normalizes candidates, evaluates hard constraints and preferences, computes proximity, tracks position lifecycles, and calculates explainable ranking scores.
- **Gemini** explains and synthesizes grounded recommendations strictly for the deterministically ranked Top 3 candidates.

---

## 2. Visual Walkthrough & Architecture

The Journey Inspector makes the complete AI search journey visible across dedicated operational stages: **Search to Decision [V1]**, **Journey Analysis [V2]**, **AI Visibility [V3]**, **AI Visibility Agent [V4]**, and **Observability [V5]**.

> **Important Scope & Architecture Note:**
> - **Local & Public Demos:** Run locally with zero external cloud dependencies (in-memory session mode or persistent local SQLite history in `.data/visibility_history.db`).
> - **Optional BigQuery History:** Persistent cloud analytics and cross-run brand tracking can be enabled separately by configuring Google Cloud BigQuery.
> - **Educational Reference Implementation:** This open-source lab teaches observable, multi-step search-agent design patterns (retrieval provenance, deterministic constraint evaluation, explainable ranking, and visibility analytics). It **does not** recreate proprietary Google Search backend systems, Google AI Overviews, or Google AI Mode.

### Grounded Local-Search Architecture
*End-to-end flow combining Gemini intent extraction, dynamic query fan-out, Google Places API (New), Google Search Grounding, deterministic constraint scoring, and grounded top-3 synthesis.*

![Grounded Local-Search Architecture showing Gemini intent extraction, query fan-out across Google Places and Google Search Grounding, deterministic ranking, and top-3 recommendations](https://raw.githubusercontent.com/hastimal/ai-search-journey-lab/main/docs/images/architecture-overview.png)

### Streamlit Search Journey Inspector UI [V1–V5]
*Interactive search journey workspace visualizing intent extraction, static map markers (A, B, C), deterministic candidate scores, verified vs. unverified constraints, and grounded final recommendations.*

![Streamlit Search Journey Inspector UI displaying static map preview, ranked top-3 coffee shop candidates with scores and provenance, and grounded final answer](https://raw.githubusercontent.com/hastimal/ai-search-journey-lab/main/docs/images/streamlit-search-journey-ui.png)

### Google ADK & MCP Conversational Agent UI [V4]
*Read-only conversational intelligence powered by Google ADK and Model Context Protocol (MCP) tools over persisted local SQLite or BigQuery visibility history.*

![AI Visibility Agent V4 console powered by Google ADK and MCP read-only analytics tools](https://raw.githubusercontent.com/hastimal/ai-search-journey-lab/main/docs/images/adk-visibility-agent-ui.png)

---

## 3. Capabilities Demonstrated

- **Structured Intent Extraction:** Multi-label classification (`informational`, `navigational`, `commercial`, `transactional`, `local_discovery`) with structured extraction of reference locations, categories, operating hours, group sizes, hard constraints, and preferences.
- **Dynamic Query Fan-Out:** LLM-driven query planner decomposing complex requests into targeted retrieval tasks routed to appropriate tools.
- **Multi-Source Retrieval with Provenance:**
  - **Google Places API (New):** Structured candidate discovery with 1-indexed retrieval positions, fan-out task IDs, query texts, and place IDs.
  - **Gemini + Google Search Grounding:** Dynamic grounding queries, web snippets, citations, and capture of actual executed Google Search queries.
- **Candidate Normalization & Deduplication:** Stable entity consolidation using unique Google Place IDs while preserving every retrieval occurrence across fan-out queries.
- **Evidence Aggregation & Provenance:** Unifies structured Places signals and web claims while preserving source tags (`GOOGLE PLACES`, `GOOGLE SEARCH`, `DERIVED`) and fan-out task IDs (`F1`, `F2`, `F3`, etc.).
- **Evidence & Citation Coverage:** Per-candidate ratios measuring supported constraint evidence coverage and web grounding citation coverage.
- **Deterministic Constraint Matrix:** Distinguishes `SUPPORTED`, `NOT_SATISFIED`, and `UNKNOWN` (`UNKNOWN != false`).
- **Position Lifecycle & Rank Movement Tracking:**
  - **Places Retrieval Position:** Initial 1-indexed position from Google Places retrieval.
  - **Evidence-Enriched Position:** Intermediary rank after factoring in multi-source evidence.
  - **Final Recommendation Position:** Final rank after comprehensive deterministic evaluation.
  - **Rank Movement ($\Delta$):** Quantified movement (`▲ +N`, `▼ -N`, `● Unchanged`) with deterministic movement explanations.
- **Transparent Score Breakdown:** Additive scoring model decomposing candidate scores into hard constraint points, preference points, proximity points, quality points, and penalties.
- **Visual Mapping:** Dynamic Google Maps Static API preview with ranked markers (`A`, `B`, `C`) and direct Google Maps destination links.
- **Grounded Answer Generation:** Structured synthesis with per-candidate summaries, evidence citations, match rationales, and explicit unknowns.
- **AI Visibility Analytics [V3]:** Target brand and competitor benchmarking measuring presence in retrieval, narrative mentions, top-3 recommendations, citation authority, and competitive SOV.
- **Google ADK Orchestration:** Agent-driven workflow orchestration separating reasoning from deterministic evaluation.
- **Streamlit Journey Inspector:** Transparent UI visualizing execution steps, wall-clock timing, rank movement badges, score breakdowns, constraint matrices, visibility dashboards, and developer traces.
- **Production Packaging & Deployment:** Multi-stage, non-root Docker container deployment to **Google Cloud Run** backed by **Google Secret Manager** and **Artifact Registry**.

---

## 4. Demo Scenarios

The pipeline operates on arbitrary local discovery questions without hardcoded logic.

### Scenario 1 — Work-Friendly Coffee Shop
```text
"Find a coffee shop near Geekdom San Antonio for 6 people to work together, preferably quiet, and open after 8 PM."
```
- **Extracted Intent:** Category: `coffee shop`, Reference Location: `Geekdom San Antonio`, Group Size: `6`, Open After: `20:00`, Hard Constraints: `[open after 8pm, group capacity 6]`, Preferences: `[quiet, suitable for working]`.
- **Classification:** `commercial`, `local_discovery`.
- **Fan-Out:** `[PLACES]` Find coffee shops near Geekdom, `[PLACES]` Verify evening operating hours, `[SEARCH]` Check group seating and workspace suitability, `[SEARCH]` Check quiet atmosphere.

### Scenario 2 — Student Group Dining
```text
"Find an Indian restaurant near Trinity University for 8 students, open after 9 PM, with vegetarian options."
```
- **Extracted Intent:** Category: `Indian restaurant`, Reference Location: `Trinity University`, Group Size: `8`, Open After: `21:00`, Hard Constraints: `[open after 9pm, group capacity 8, vegetarian options]`.
- **Classification:** `commercial`, `local_discovery`.

### Scenario 3 — Beacon / Hudson Valley Suggested Demo Prompt *(Optional Preset — Not App Default)*
Selectable from **Quick Demo Presets → `Coffee Shop @ Beacon, NY (Hudson Valley Demo)`** (while `Coffee Shop @ Geekdom` remains the default query):
```text
"Find the best quiet coffee shop near Beacon, NY for six people, with Wi‑Fi and group seating, open after 8 PM. Compare the top three and recommend one."
```
- **Extracted Intent:** Category: `coffee shop`, Reference Location: `Beacon, NY`, Group Size: `6`, Open After: `20:00`, Hard Constraints: `[Wi-Fi, group seating]`, Preferences: `[quiet]`, Requested Result Count: `3`.
- **Workflow Exercised:** Triggers multi-query fan-out across Google Places API (New) and Google Search Grounding, multi-source evidence & citation aggregation, deterministic constraint scoring (`SUPPORTED` / `UNKNOWN` / `NOT_SATISFIED`), top-3 comparison, static map markers (`A`, `B`, `C`), and a grounded recommendation.

### Scenario 4 — UOC Barcelona DevFest Demo Prompt *(Optional Preset — Not App Default)*
Selectable from **Quick Demo Presets → `Barcelona Coffee Shop Search`** (while `Coffee Shop @ Geekdom` remains the default query):
```text
"Find a quiet coffee shop near UOC campus in Barcelona for six people, with Wi‑Fi and group seating, open after 8 PM. Compare the top three and recommend one."
```
- **Extracted Intent:** Category: `coffee shop`, Reference Location: `UOC campus in Barcelona`, Group Size: `6`, Open After: `20:00`, Hard Constraints: `[Wi-Fi, group seating]`, Preferences: `[quiet]`, Requested Result Count: `3`.
- **Workflow Exercised:** Exercises query fan-out, Google Search Grounding, Google Places/Maps local results, deterministic constraint evaluation, top-3 ranking comparison, grounded recommendation, and full OpenTelemetry execution traces.

---

## 5. Architecture

See the [architecture guide](docs/ARCHITECTURE.md) for the query lifecycle,
source-code map, evidence contracts, V3/V4 visibility, observability and
deployment boundaries.

```text
                                              User Question
                                                    │
                                                    ▼
                                           Gemini / Google ADK
                                                    │
                                                    ▼
                                          Dynamic Query Fan-Out
                                                    │
                                ┌───────────────────┴───────────────────┐
                                ▼                                       ▼
                       Google Places API                        Gemini +
                             (New)                       Google Search Grounding
                                │                                       │
                       Structured Local Data               Qualitative Web Evidence
                       - Operating hours                   - Grounded text
                       - Coordinates (lat/lon)             - Executed search queries
                       - Ratings & review counts           - Source domains & URLs
                       - Category / Primary type           - Text grounding citations
                       - Google Maps URLs                               │
                                │                                       │
                                └───────────────────┬───────────────────┘
                                                    │
                                                    ▼
                                        Candidate Normalization
                                        (Deduplicate on Place ID)
                                                    │
                                                    ▼
                                           Evidence Aggregation
                                         (Multi-Source Provenance)
                                                    │
                                                    ▼
                                        Deterministic Constraints
                                   (SUPPORTED / UNKNOWN / NOT_SATISFIED)
                                                    │
                                                    ▼
                                          Deterministic Ranking
                                      (Hard/Pref Weights + Proximity)
                                                    │
                    ┌───────────────────────────────┴───────────────────────────────┐
                    ▼                               ▼                               ▼
       ┌─────────────────────────┐     ┌─────────────────────────┐     ┌─────────────────────────┐
       │   V1: Recommendations   │     │   V2: Ranking Analysis  │     │  V3: Visibility Analysis│
       ├─────────────────────────┤     ├─────────────────────────┤     ├─────────────────────────┤
       │ • Top 3 Grounded Picks  │     │ • Multi-query provenance│     │ • Target brand metrics  │
       │ • Static Map & Markers  │     │ • Score decomposition   │     │ • Competitor SOV        │
       │ • Constraint matrix     │     │ • Rank movement (Δ)     │     │ • Owned citation audit  │
       │ • Grounded answer prose │     │ • Positional lifecycle  │     │ • Mention & rec. rates  │
       └─────────────────────────┘     └─────────────────────────┘     └────────────┬────────────┘
                                                                                    │
                                                                   ┌────────────────┴────────────────┐
                                                                   ▼                                 ▼
                                                       ┌───────────────────────┐         ┌───────────────────────┐
                                                       │  Session (In-Memory)  │         │   Optional BigQuery   │
                                                       │  • Default / Local    │         │   • Long-term History │
                                                       │  • Zero Setup         │         │   • Cross-run Trends  │
                                                       └───────────────────────┘         └───────────────────────┘
```

---

## 6. Journey Inspector UI

The Journey Inspector UI makes every stage of the AI search pipeline inspectable in real-time rather than treating the model as an opaque black box:

1. **Original Question & Presets:** Quick demonstration prompts or custom inputs.
2. **Live Execution Timeline:** Wall-clock monotonic elapsed time per step with progress indicators (`✓` completed, `→` running, `○` pending, `✗` failed).
3. **Inspectable Step Expanders:**
   - **Search Grounding Details:** Distinct breakdown of planner query vs. executed Google Search queries and resolved source domains.
   - **Candidate Normalization:** Raw record count, unique places retained, and duplicates removed.
   - **Evidence Sample:** Structured Places data alongside specific Search claims and fan-out task IDs.
   - **Constraint Matrix Sample:** Multi-source constraint evaluation table.
   - **Ranking Factors:** Score breakdowns (hard constraints, preferences, proximity bonus, quality bonus).
4. **Interactive Tabs:**
   - **🎯 Recommendations & Intent:** Grounded summary, candidate cards, Static Map preview, and parsed intent.
   - **🔀 Planner Query Fan-Out:** Tool routing (`GOOGLE_PLACES` vs. `GOOGLE_SEARCH`), goals, and queries.
   - **📊 Constraint Matrix & Metrics:** Full candidate evaluation matrix.
   - **🔎 Evidence Inspector:** Deep claim-by-claim citations and source URLs.
   - **🛠️ ADK Developer Trace:** Raw execution trace log.

> **Planner Query Fan-Out vs. Executed Google Search Queries:**  
> The planner query fan-out is generated by the application's reasoning layer. Executed Google Search queries represent the queries performed by Google Search grounding as reported in the response metadata.

---

## 7. Evidence & Constraint Evaluation Model

Constraint evaluations are strictly separated into 3 explicit states:

| Status | Symbol | Meaning | Scoring Impact |
| :--- | :---: | :--- | :--- |
| **`SUPPORTED`** | `✓` | Positive evidence confirms the constraint is satisfied. | Positive points applied (+25 hard, +10 pref). |
| **`NOT_SATISFIED`** | `✗` | Explicit evidence or data shows the criterion was not met (e.g., closed at target hour). | Penalty applied (-35 hard, -10 pref). |
| **`UNKNOWN`** | `?` | Neither Places nor Search contained evidence confirming or denying the constraint. | **Neutral (0 pts). `UNKNOWN != false`.** |

### Coverage Metrics
- **Evidence Coverage:** Ratio of constraints with positive evidence (`SUPPORTED`) out of total applicable constraints:
  $$\text{Evidence Coverage} = \frac{|\text{Supported Constraints}|}{|\text{Total Constraints}|}$$
- **Citation Coverage:** Ratio of constraints supported by verified external citations (e.g. web search grounding):
  $$\text{Citation Coverage} = \frac{|\text{Constraints with Cited Sources}|}{|\text{Total Constraints}|}$$

### Sample Constraint Matrix

| Candidate | Open After 8 PM | Group Capacity (6) | Quiet Atmosphere | Work Friendly | Evidence Cov. |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Local Coffee A** | `✓ PLACES [F2]` | `✓ SEARCH [F3]` | `?` | `✓ SEARCH [F4]` | 75% |
| **Local Candidate B** | `✗ PLACES [F1]` | `?` | `?` | `?` | 0% |

### Provenance Tracking
Every evidence item maintains strict source provenance:
- **`GOOGLE PLACES`**: Derived directly from verified Google Places API attributes (e.g. `regularOpeningHours`).
- **`GOOGLE SEARCH`**: Extracted from web search grounding chunks with associated source titles, domains, and URLs.
- **`DERIVED`**: Computed by deterministic code (e.g., Haversine distance, constraint matrices, rank scores).

---

## 8. Deterministic Ranking Logic & Position Lifecycle

**LLMs do not choose the winner.** Candidate ranking is computed by deterministic Python logic using explicit scoring rules:

### Position Lifecycle
1. **Places Retrieval Position ($P_{\text{retrieval}}$):** The initial 1-indexed rank returned by Google Places Text Search.
2. **Evidence-Enriched Position ($P_{\text{evidence}}$):** Position after incorporating multi-source evidence and initial constraint satisfaction.
3. **Final Recommendation Position ($P_{\text{rec}}$):** Final rank after applying the full additive scoring formula.
4. **Rank Movement ($\Delta$):**
   $$\Delta = P_{\text{retrieval}} - P_{\text{rec}}$$
   - $\Delta > 0$: Candidate moved up (`▲ +N`) due to strong constraint satisfaction or proximity.
   - $\Delta < 0$: Candidate moved down (`▼ -N`) due to failed hard constraints or distant location.
   - $\Delta = 0$: Candidate position unchanged (`● Unchanged`).

### Transparent Score Breakdown
Candidate scores are decomposed into distinct, inspectable components:

$$\text{Total Score} = \text{Hard Points} + \text{Preference Points} + \text{Proximity Points} + \text{Quality Points} + \text{Penalties}$$

- **Hard Constraints:** `+25.0` per supported constraint; `-35.0` penalty per unsatisfied constraint.
- **Preferences:** `+10.0` per supported preference; `-10.0` deduction per unsatisfied preference.
- **Unknown Constraints:** Neutral weight (`0.0`), preventing missing web claims from penalizing valid local businesses.
- **Proximity Bonus:** Smoothly decaying Haversine distance bonus up to `+12.0` points:
  $$\text{Bonus} = \frac{12.0}{1.0 + \text{Distance in Miles}}$$
- **Quality Signal:** Bounded secondary bonus based on Google rating (up to `+6.0` pts) and logarithmically saturated user review count (up to `+4.0` pts).
- **Category Eligibility:** Hard filter ensuring candidate place types align with the user's requested category.

---

## 9. Technology Stack

| Technology | Role in Architecture |
| :--- | :--- |
| **Gemini API (`gemini-3.6-flash` / `gemini-3.5-flash-lite`)** | Natural language intent extraction, query fan-out planning, and grounded answer synthesis with resilient fallback. |
| **Google GenAI Python SDK (`google-genai`)** | Official Python interface for structured output schemas and search grounding. |
| **Google ADK (`google-adk`)** | Agentic orchestration framework structuring reasoning, tools, and execution steps. |
| **Google Search Grounding** | Web search tool grounding LLM reasoning with real-time web citations and sources. |
| **Google Places API (New)** | Structured local search, entity details, operating hours, and reference location resolution. |
| **Google Maps Static API** | Rendered map imagery displaying labeled markers (`A`, `B`, `C`) for top-ranked venues. |
| **Streamlit** | Interactive Journey Inspector UI for step-by-step pipeline inspection across four capability tabs. |
| **Pydantic / Pydantic Settings** | Strict schema validation, data modeling, and environment configuration. |
| **Docker** | Multi-stage, non-root container packaging (`python:3.12-slim`). |
| **Google Artifact Registry** | Secure container image repository in GCP. |
| **Google Cloud Run** | Fully managed serverless container runtime. |
| **Google Secret Manager** | Secure, decoupled runtime storage for Gemini and Google Maps API keys. |
| **pytest / Ruff / mypy** | Unit testing (340+ tests), linting, and strict static type checking. |

---

## 10. Project Structure

```text
ai-search-journey-lab/
├── assets/                          # UI assets and branding logos
│   ├── ai-search-journey-lab.png    # Live Journey Inspector screenshot
│   ├── gdg.svg
│   ├── gdg.jpeg
│   └── google-for-startup.webp
├── scripts/                         # Automation and demo CLI scripts
│   ├── bootstrap_gcp.sh             # One-time GCP infrastructure provisioning
│   ├── bootstrap_bigquery_v3.sh     # BigQuery dataset & table setup for V3/V4
│   ├── deploy_cloud_run.sh          # Automated Docker build, push, and Cloud Run deploy
│   ├── delete_cloud_run.sh          # Safe cleanup script for Cloud Run service & images
│   ├── run_app.py                   # Local Streamlit runner
│   ├── demo_journey_v2.py           # v2.0.0 Search Journey Optimization (SJO) CLI demo
│   ├── demo_intent_extraction.py    # Intent parsing CLI demo
│   ├── demo_fanout.py               # Query fan-out CLI demo
│   ├── demo_places.py               # Places retrieval CLI demo
│   ├── demo_search_grounding.py     # Search grounding CLI demo
│   ├── demo_evidence.py             # Evidence aggregation CLI demo
│   ├── demo_constraints.py          # Constraint matrix CLI demo
│   ├── demo_ranking.py              # Deterministic ranking CLI demo
│   ├── demo_static_map.py           # Maps preview CLI demo
│   ├── demo_answer.py               # Grounded answer synthesis CLI demo
│   ├── demo_visibility_v3.py        # V3 AI Visibility scan CLI demo
│   ├── demo_visibility_agent_v4.py  # V4 AI Visibility Agent CLI demo
│   └── demo_adk.py                  # End-to-end ADK agent CLI demo
├── src/ai_search_journey/           # Core library package
│   ├── __init__.py                  # Package exports
│   ├── models.py                    # Domain Pydantic schemas and Enums
│   ├── config.py                    # Environment and settings configuration
│   ├── planner.py                   # Structured intent extraction
│   ├── fanout.py                    # Query fan-out generation
│   ├── places.py                    # Google Places API client
│   ├── search.py                    # Google Search grounding client
│   ├── normalize.py                 # Candidate deduplication and normalization
│   ├── evidence.py                  # Multi-source evidence aggregation
│   ├── constraints.py               # Deterministic constraint evaluation engine
│   ├── ranking.py                   # Scoring and explainable ranking engine
│   ├── static_map.py                # Google Maps Static API URL generator
│   ├── answer.py                    # Grounded answer synthesis with resilience
│   ├── app.py                       # Streamlit Journey Inspector application (4 tabs)
│   ├── ui_assets.py                 # UI branding and logo helpers
│   ├── ui_formatters.py             # UI table, badge, and timeline formatters
│   ├── adk/                         # Google ADK agent implementation
│   │   ├── __init__.py
│   │   ├── agent.py                 # SearchJourneyAgent root orchestrator
│   │   └── tools.py                 # ADK tool wrappers
│   ├── evaluation/                  # Journey quality metrics, fixtures & regression runner
│   └── visibility/                  # V3/V4 AI Visibility engine & Agent
│       ├── models.py                # Visibility schemas & brand metrics
│       ├── extractor.py             # Signal extractor & Gemini grounding
│       ├── metrics.py               # Share of Voice & visibility calculator
│       ├── repository.py            # BigQuery persistence & schema manager
│       ├── mcp_server.py            # Read-only MCP analytical tools
│       ├── agent.py                 # V4 ADK conversational agent
│       ├── ui.py                    # V3 AI Visibility Streamlit tab
│       └── ui_v4.py                 # V4 AI Visibility Agent Streamlit tab
├── evals/                           # Regression dataset (search_journeys.v1.json) & fixtures
├── tests/                           # Comprehensive test suite (340+ tests)
├── Dockerfile                       # Production multi-stage Dockerfile
├── .dockerignore                    # Build context exclusions
├── pyproject.toml                   # Project dependencies and tool configurations
└── README.md                        # Documentation
```

---

## 11. Local Setup & Testing

### Prerequisites
- Python 3.12+
- Google Cloud Project with Gemini API and Places API enabled
- Valid API keys for Gemini and Google Maps

### Installation

```bash
# 1. Clone repository
git clone https://github.com/hastimal/ai-search-journey-lab.git
cd ai-search-journey-lab

# 2. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install package and development dependencies
pip install -e ".[bigquery,v4-agent,dev]"

# 4. Configure environment variables
cp .env.example .env
```

Edit `.env`:
```env
GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
GEMINI_MODEL="gemini-3.6-flash"
GEMINI_FALLBACK_MODEL="gemini-3.5-flash-lite"
GOOGLE_MAPS_API_KEY="YOUR_GOOGLE_MAPS_API_KEY"
LOG_LEVEL="INFO"
```

### Environment Diagnostics (`doctor`)

Diagnose common environment and configuration issues before running the lab:

```bash
ai-search-journey-lab doctor
```

This inspects Python version, core dependencies, API configurations (safely masked), Docker daemon availability, and port conflicts with actionable remediation tips.

### Running Tests & Quality Checks

```bash
# Run test suite
python -m pytest -v

# Run linter
python -m ruff check .

# Run static type checker
python -m mypy src
```

### Evaluation & Regression Dataset

Measure journey quality (constraint, evidence, and citation coverage, source diversity, rank movement, unsupported claims, and stability) and catch regressions with a version-controlled dataset of 20+ representative queries:

```bash
# Offline, deterministic subset (also runs in CI via pytest). No API keys needed.
ai-search-journey-lab eval

# All cases against live Gemini / Google APIs, with a JSON report
ai-search-journey-lab eval --live --json report.json
```

See the [Evaluation Framework guide](https://github.com/hastimal/ai-search-journey-lab/blob/main/docs/evaluation.md) for metric definitions and the [Regression Dataset guide](https://github.com/hastimal/ai-search-journey-lab/blob/main/evals/README.md) for how to add cases.

---

## 12. Running the Journey Inspector Locally

Launch the Streamlit GUI and local observability stack in one step:

```bash
python scripts/run_app_locally.py
```

*(This automatically starts the local Dockerized Observability stack, confirms Grafana/Prometheus/Tempo provisioning, and launches Streamlit at `http://localhost:8502` or `http://localhost:8501`).*

Alternatively, launch standalone Streamlit in-memory without Docker:
```bash
streamlit run src/ai_search_journey/app.py
```

### Application Architecture: Five Capability Tabs

The Journey Inspector organizes inspection and evaluation into five dedicated capability tabs:

```text
┌───────────────────────────┬───────────────────────────┬───────────────────────────┬───────────────────────────┬───────────────────────────┐
│  Search to Decision [V1]  │   Journey Analysis [V2]   │    AI Visibility [V3]     │ AI Visibility Agent [V4]  │    Observability [V5]     │
├───────────────────────────┼───────────────────────────┼───────────────────────────┼───────────────────────────┼───────────────────────────┤
│ • Interactive AI search   │ • Multi-query candidate   │ • Brand presence & SOV    │ • Conversational natural  │ • In-memory OpenTelemetry │
│ • Grounded recommendations│   retrieval provenance    │ • Narrative mention rate  │   language agent          │   trace execution trees   │
│ • Constraint matrix       │ • Explainable rank        │ • Owned citation analysis │ • Grounded in read-only   │ • Step latency breakdowns │
│ • Static map preview      │   movement (Δ) tracking   │ • Competitor benchmark    │   BigQuery scan history   │ • Zero-leak redaction     │
│ • ADK execution trace     │ • Transparent score       │ • BigQuery or in-memory   │ • ADK + local MCP tools   │ • Optional local Grafana, │
│                           │   decomposition           │   session history         │ • Discovery-first answers │   Prometheus & Tempo stack│
└───────────────────────────┴───────────────────────────┴───────────────────────────┴───────────────────────────┴───────────────────────────┘
```

- **Search to Decision [V1]:** End-to-end user-facing search journey from question to grounded recommendations, constraint validation, static map rendering, and live developer execution traces.
- **Journey Analysis [V2]:** Deep-dive provenance tracking, transparent score breakdowns (hard points, preferences, proximity, penalties), and deterministic rank movement explanations ($\Delta$).
- **AI Visibility [V3]:** Reuses completed search journeys to quantify brand presence, narrative mention rates, recommendation rates, owned citation rates, and share of voice against competitors.
- **AI Visibility Agent [V4]:** Natural language agent grounded in persisted BigQuery visibility scans, answering strategic questions via read-only Model Context Protocol (MCP) analytics tools.
- **Observability [V5]:** Process-local, zero-external-dependency OpenTelemetry tracing and inspection with bounded in-memory storage, timeline visualizer, and optional local Dockerized Grafana stack.

---

### Observability [V5] & Local AgentOps Stack (Bonus-B)

AI Search Journey Lab provides comprehensive, **local-first OpenTelemetry observability** across all V1–V4 search and agent workflows.

#### Architecture

```text
Streamlit / V1 / V3 / V4 Workflows
              │
              ▼
     OpenTelemetry (In-Memory + OTLP)
              │
              ▼
     OTel Collector (Port 4318)
          /        \
         v          v
      Tempo      Prometheus
      (Port 3200) (Port 9090)
         \          /
          \        /
              v
           Grafana
         (Port 3000)
```

- **Local In-Process Telemetry:** Always active by default. Traces, span hierarchies, and timing breakdowns are buffered in a bounded in-memory FIFO store and immediately inspectable in the **Observability [V5]** tab without any external servers or Docker containers required.
- **Optional Local Dockerized Stack:** When enabled, traces and metrics are exported via standard OTLP JSON to an OpenTelemetry Collector, which routes traces to **Grafana Tempo** and exposes metrics to **Prometheus**, visualizable inside an auto-provisioned **Grafana AgentOps Dashboard**.

#### 1. In-App Observability [V5] UI

The **Observability [V5]** tab provides deep runtime inspection directly within Streamlit:
- **Workflow Filtering:** Filter executions by stage (`All Stages`, `V1 Search Journey`, `V3 Visibility Scan`, `V4 Agent Chat`).
- **Execution Run Selector:** Cleanly isolated selector to switch between execution runs with automatic state reset.
- **Run Timeline & Metrics:** Total duration (ms), span count, and execution status (`OK` / `ERROR`).
- **Span Execution Trace:** Hierarchical tree with microsecond timing, status badges, sanitized attributes, and error capture.
- **AgentOps Navigation:** Direct action buttons to open the local Grafana Dashboard and Tempo Explore.

#### 2. Grafana AgentOps Dashboard & Metrics

The provisioned Grafana dashboard (`AI Search Journey — Observability Overview`) correlates metrics, throughput, latency, and distributed traces:
- **Observed Execution Counts:** Counter increase cards for `V1 Journey Executions`, `V3 Visibility Scans`, `V4 Agent Chat Turns`, and `Workflow Failures` over the selected Grafana time window.
- **Throughput by Stage:** Live request rate graph (`req/s`) partitioned by workflow stage (`v1`, `v3`, `v4`).
- **Average Duration by Stage:** Moving latency averages calculated from duration sums and counts.
- **V4 AgentOps Trace Table:** Dedicated TraceQL panel filtered to `workflow.stage = v4` with deep links into Tempo waterfalls.

![Grafana AgentOps Observability Dashboard showing V1, V3, and V4 execution volumes, Prometheus stage throughput and latency charts, and Tempo TraceQL traces](https://raw.githubusercontent.com/hastimal/ai-search-journey-lab/main/docs/images/grafana-observability-dashboard.png)
*Figure: Auto-provisioned Grafana AgentOps dashboard correlating Prometheus metrics, stage throughput, and Tempo traces.*

#### 3. V4 AgentOps Trace Hierarchy

V4 Visibility Agent chat interactions emit structured span hierarchies where model reasoning and tool invocation latencies are accurately measured:

```text
v4.agent.chat_turn
├── v4.agent.load_context      (Context preparation & session loading)
├── v4.agent.gemini_generate   (Model reasoning, token generation & MCP tool calls)
└── v4.agent.response          (Response formatting & presentation)
```

#### 4. Privacy & Telemetry Guard

Telemetry is engineered with strict privacy boundaries:
- **Local Telemetry & Privacy Guard:** Raw prompts, credentials, user inputs, and sensitive content are never exported as telemetry attributes or metric labels.
- **Zero Sensitive Metric Labels:** Prometheus metric labels maintain low cardinality (`stage="v1|v3|v4"`, `status="ok|error"`) and strictly exclude trace IDs, session IDs, and user text.
- **Local-Only:** Telemetry is buffered in-process and only sent to the local Dockerized OpenTelemetry collector when configured; no external SaaS or third-party monitoring services are contacted.

#### 5. Local Quick Start & URLs

**Recommended (One-Step Launch):**
```bash
python scripts/run_app_locally.py
```
*(Starts the Docker observability stack, verifies Grafana provisioning, and starts Streamlit).*

<details>
<summary><strong>Advanced / Manual Two-Command Flow</strong></summary>

```bash
# 1. Start Docker observability stack manually
docker compose -f docker-compose.observability.yml up -d

# 2. Start Streamlit app
streamlit run src/ai_search_journey/app.py
```
</details>

**Local Endpoints:**
| Service | URL | Purpose |
| :--- | :--- | :--- |
| **Streamlit App** | [http://localhost:8502](http://localhost:8502) (or `8501`) | Journey Inspector & Observability [V5] UI |
| **Google ADK Web UI** | [http://127.0.0.1:8000](http://127.0.0.1:8000) | Interactive ADK Web console (`ai-search-journey-lab adk-web`) |
| **Grafana** | [http://localhost:3000](http://localhost:3000) | Observability UI (`admin` / `admin` or anonymous) |
| **Grafana AgentOps Dashboard** | [http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview](http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview) | Overview dashboard for V1–V4 stages |
| **Tempo Explore** | [http://localhost:3000/explore](http://localhost:3000/explore) | Distributed trace exploration |
| **Prometheus** | [http://localhost:9090](http://localhost:9090) | Metrics scraping & PromQL queries |
| **OTel Collector (OTLP HTTP)** | `http://localhost:4318` | Ingestion endpoint for traces & metrics |
| **Tempo Ingestion** | `http://localhost:3200` | Direct Tempo HTTP endpoint |

#### 6. Environment Variables

Configure via `.env` or shell environment:
```env
# Optional: Local Dockerized Observability Stack
OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:4318"
OTEL_SERVICE_NAME="ai_search_journey"
OTEL_METRICS_ENABLED=true
GRAFANA_URL="http://localhost:3000"
```

For complete architectural details, configuration files, and troubleshooting, see the [Bonus-B Dockerized Observability Guide](https://github.com/hastimal/ai-search-journey-lab/blob/main/docs/bonus-b-dockerized-observability.md).

---

### AI Visibility Agent [V4] (Read-Only Conversational Agent)

The **V4 AI Visibility Agent** provides a natural language conversational interface over persisted V3 visibility history.

> [!IMPORTANT]
> **Strict Read-Only Architecture:**
> - V4 is an **AI Visibility Agent**, not a new scan engine. It strictly queries historical data already persisted by V3 scans in SQLite or BigQuery.
> - **No write operations:** V4 never writes to storage backends, inserts records, or triggers new V1/V3 live scans.
> - **Configurable storage backend:** Supports persistent local storage via SQLite (default for local workflows) or BigQuery for cloud deployments.

#### History Backend Architecture

Both V3 visibility scan writes and V4 MCP analytics tools share the exact same configured backend:

```mermaid
flowchart TD
    subgraph Local_Mode ["LOCAL MODE (AI_SEARCH_HISTORY_BACKEND=local)"]
        V3_L[V3 Visibility Scan] --> SQLite[(Local SQLite History: .data/visibility_history.db)]
        SQLite --> MCP_L[MCP Server]
        MCP_L --> Agent_L[V4 AI Visibility Agent]
        Agent_L --> Chatbot_L[Chatbot UI]
    end

    subgraph Cloud_Mode ["CLOUD MODE (AI_SEARCH_HISTORY_BACKEND=bigquery)"]
        V3_C[V3 Visibility Scan] --> BQ[(BigQuery History: ai_search_journey_v3)]
        BQ --> MCP_C[MCP Server]
        MCP_C --> Agent_C[V4 AI Visibility Agent]
        Agent_C --> Chatbot_C[Chatbot UI]
    end
```

#### Backend Configuration Settings

| Setting | Values | Default | Description |
| :--- | :--- | :--- | :--- |
| `AI_SEARCH_HISTORY_BACKEND` | `local` \| `bigquery` | `local` (in local launcher) | Active backend for both V3 writing and V4/MCP reading. |
| `LOCAL_HISTORY_DB_PATH` | File path | `.data/visibility_history.db` | Local SQLite database file location (automatically initialized). |
| `BIGQUERY_PROJECT` | GCP Project ID | `None` | Google Cloud project ID (required if `bigquery` is selected). |
| `BIGQUERY_DATASET` | Dataset ID | `ai_search_journey_v3` | BigQuery dataset containing fact tables. |
| `BIGQUERY_LOCATION` | Region | `US` | BigQuery dataset location. |

- **Local Backend (`local`):** Automatically initializes schema on first write/read in `.data/visibility_history.db`. Survives application restarts and is shared seamlessly between Streamlit and MCP subprocesses without requiring BigQuery or GCP credentials.
- **Clearing Local History:** Simply delete `.data/visibility_history.db` (e.g. `rm -rf .data/`). It will be recreated cleanly on the next scan.
- **BigQuery Backend (`bigquery`):** Explicitly queries Google Cloud BigQuery. If the configured dataset or credentials are unavailable, actionable error messages are returned without silent fallbacks or credential leakage.

#### Architecture Flow

```mermaid
flowchart TD
    User([Streamlit UI Composer]) -->|Natural language question| Agent[Gemini / Google ADK Agent]
    Agent -->|Stdio JSON-RPC tool calls| MCP[Local MCP Server]
    MCP -->|Local SQLite or BigQuery| Store[(Visibility History)]
    Store -.->|Historical metrics & scan bounds| MCP
    MCP -.->|Structured tool results| Agent
    Agent -->|Grounded conversational answer| User

    subgraph Boundaries ["Strict Operational Boundaries"]
        style Boundaries fill:#1e293b,stroke:#dc2626,stroke-width:1px,stroke-dasharray: 5 5
        B1["🔒 Read-Only Analytics (No writes from V4)"]
        B2["🚫 Isolated from V1/V3 (Cannot trigger live scans)"]
    end
```

#### Grounding & Discovery Behavior
- **Discovery-First Grounding:** Before analyzing broad questions (e.g. asking about "available history", "latest trends", or when a brand/date range is omitted), the agent calls `get_available_history` to discover actual scan counts, earliest/latest scan timestamps, and real persisted `brand_id` values. It never invents placeholder brands (e.g. default "nike") or arbitrary date ranges.
- **Brand Scope:** Broad history prompts compare across available discovered brands; brand-specific queries should reference real persisted `brand_id` identifiers.
- **Trend Inferences:** Trend analysis strictly requires multiple distinct scan dates. Multiple scans executed on a single day provide window comparisons but do not imply a chronological trend.

#### Try V4: Example Prompts
You can query the V4 agent using natural questions such as:
- `Give me a visibility summary for the available history. Use the most recent available scan window.`
- `What should I do for better ranking compared to my competitors?`
- `Analyze citations for pullman_coffee using the most recent available scan window.`

*(Note: Brand IDs like `pullman_coffee` must exist in your persisted BigQuery visibility history to return brand-specific metrics).*

---

## 13. Running with Docker

### Build Image
```bash
docker build -t ai-search-journey-lab:local .
```

### Run Container
```bash
docker run --rm \
  -p 8080:8080 \
  --env-file .env \
  ai-search-journey-lab:local
```

Access the application at `http://localhost:8080`.

Verify container health:
```bash
curl http://localhost:8080/_stcore/health
```

---

## 13B. Running on Local Kubernetes (Docker Desktop / `kind` + Helm)

In addition to local Python/Docker Compose and Cloud Run, the repository includes a production-quality **Helm chart** (`deploy/helm/ai-search-journey-lab/`) and a one-command **Kubernetes orchestrator** (`scripts/run_k8s_local.sh`) that works seamlessly on **Docker Desktop's multi-node Kubernetes cluster** (`docker-desktop`) as well as **`kind`**. It deploys the Streamlit app alongside an in-cluster OpenTelemetry Collector, Grafana Tempo, Prometheus, **`kube-state-metrics`**, **`node-exporter`** (DaemonSet), and Grafana (with both the AgentOps dashboard and the **"Kubernetes Cluster Overview"** dashboard pre-provisioned).

### Prerequisites
- **Docker** (running daemon, e.g., Docker Desktop with Kubernetes enabled, or `kind` `v0.20+`)
- **`kubectl`** (`v1.28+`)
- **`helm`** (`v3.12+` or `v4+`)
- **`GEMINI_API_KEY`** and **`GOOGLE_MAPS_API_KEY`** exported in your shell or configured in `.env` *(injected into an in-cluster Kubernetes `Secret` at deploy time — never stored in Helm values or Git)*.

### Architecture in Local Kubernetes

```mermaid
flowchart LR
    subgraph External_Google_APIs ["External Google Cloud & AI APIs"]
        Gemini["Gemini API & Google Search Grounding"]
        Maps["Google Places API (New) & Static Maps"]
    end

    subgraph K8s_Cluster ["Local Kubernetes Cluster (Docker Desktop 3-Node or kind) · Namespace: ai-search-journey"]
        Secret[("K8s Secret: ai-search-journey-secrets")]
        CM[("ConfigMaps: app & observability")]
        PVC[("Optional PVC: sqlite-pvc (/app/.data)")]

        App["Streamlit App Pod (non-root UID 1000)"]
        OTel["OpenTelemetry Collector (:4317 / :4318 / :8889)"]
        Tempo["Grafana Tempo (:3200)"]
        KSM["kube-state-metrics (:8080)"]
        NodeExp["node-exporter DaemonSet (:9100 on all nodes)"]
        Kubelet["Kubelet /metrics/resource & /metrics/cadvisor"]
        Prom["Prometheus (:9090)"]
        Grafana["Grafana (:3000)"]

        Secret -.->|env secretKeyRef| App
        CM -.->|envFrom / mounts| App
        PVC <-->|SQLite V3/V4 history| App

        App -->|OTLP HTTP JSON :4318| OTel
        OTel -->|OTLP gRPC :4317| Tempo
        Prom -->|Scrape :8889| OTel
        Prom -->|Scrape :3200| Tempo
        Prom -->|Scrape :8080| KSM
        Prom -->|Scrape :9100| NodeExp
        Prom -->|Scrape HTTPS| Kubelet
        Grafana -->|PromQL :9090| Prom
        Grafana -->|TraceQL :3200| Tempo
    end

    App <-->|HTTPS| Gemini
    App <-->|HTTPS| Maps
```

### One-Command Quick Start

```bash
# Auto-detects active 'docker-desktop' cluster (or creates/reuses kind cluster),
# builds local image, creates K8s Secret, deploys Helm chart (App + OTel Collector +
# Tempo + Prometheus + kube-state-metrics + node-exporter + Grafana), and waits for Ready:
./scripts/run_k8s_local.sh up
```

*(Optional flags: `--context docker-desktop` or `--kind` explicitly selects the target cluster; `--no-build` reuses an already built `ai-search-journey-lab:local` image; `--no-pvc` switches SQLite storage from a `PersistentVolumeClaim` to an ephemeral `emptyDir` volume).*

### Port-Forward Commands & Local URLs

After `bash ./scripts/run_k8s_local.sh up` completes, expose all four cluster services locally with a single command (or run individual `kubectl port-forward` commands):

```bash
# Option A: Forward App (8502), Grafana (3000), Prometheus (9090), and Tempo (3200) together
bash ./scripts/run_k8s_local.sh port-forward

# Option B: Individual kubectl port-forward commands
kubectl -n ai-search-journey port-forward svc/ai-search-journey-lab 8502:8080 &
kubectl -n ai-search-journey port-forward svc/grafana 3000:3000 &
kubectl -n ai-search-journey port-forward svc/prometheus 9090:9090 &
kubectl -n ai-search-journey port-forward svc/tempo 3200:3200 &
```

| Service | Local URL | Purpose |
| :--- | :--- | :--- |
| **Streamlit App (V1–V5)** | http://localhost:8502 | Search Journey Inspector, AI Visibility, and V5 Observability |
| **Grafana UI** | http://localhost:3000 | Unified metrics & trace UI (anonymous Editor or `admin` / `admin`) |
| **Grafana AgentOps Dashboard** | http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview | Auto-provisioned V1–V4 AgentOps dashboard |
| **Kubernetes Cluster Overview** | http://localhost:3000/d/kubernetes-cluster-overview/kubernetes-cluster-overview | Node count, readiness, names/roles, CPU & memory utilization, pod count by node, and pod status |
| **Tempo Explore** | http://localhost:3000/explore | TraceQL search & distributed span waterfalls |
| **Prometheus Targets** | http://localhost:9090/targets | Verify `kube-state-metrics`, `kubernetes-node-exporter`, `kubernetes-nodes-resource`, `kubernetes-nodes-cadvisor`, `otel-collector`, `prometheus`, and `tempo` scrape health |

### Inspecting Status, Logs, and Teardown

```bash
# Inspect cluster nodes, Helm release, pods, daemonsets, services, and PVCs
./scripts/run_k8s_local.sh status

# Tail logs across all pods or a single component
# (app | otel-collector | tempo | prometheus | grafana | kube-state-metrics | node-exporter)
./scripts/run_k8s_local.sh logs
./scripts/run_k8s_local.sh logs app -f

# Uninstall Helm release and delete namespace
./scripts/run_k8s_local.sh down

# Delete the entire local kind cluster (when targeting kind)
./scripts/run_k8s_local.sh down --kind --delete-cluster
```

### Kubernetes Hardening Highlights
- **Non-Root Security Contexts:** Every pod and DaemonSet runs with `runAsNonRoot: true`, explicit non-zero UIDs (`1000` for Streamlit app, `10001` for OTel Collector/Tempo, `65534` for Prometheus, `kube-state-metrics`, and `node-exporter`, `472` for Grafana), `allowPrivilegeEscalation: false`, `seccompProfile: RuntimeDefault`, and `capabilities.drop: ["ALL"]`.
- **Cluster & Node Observability:** Deploys `kube-state-metrics` with least-privilege read-only `ClusterRole` RBAC, a `node-exporter` `DaemonSet` tolerating `control-plane` `NoSchedule` taints across all cluster nodes, and Prometheus Kubernetes SD scraping for `kube-state-metrics`, `node-exporter`, kubelet `/metrics/resource`, and kubelet `/metrics/cadvisor`.
- **Resource Requests & Limits + Probes:** Every container defines CPU/memory requests & limits and HTTP `readinessProbe` + `livenessProbe` checks (`/_stcore/health`, `/api/health`, `/-/ready`, `/ready`, `/livez`, and OTel `health_check` `:13133`).
- **Persistent SQLite History:** Enabled by default via a `1Gi` `PersistentVolumeClaim` mounted at `/app/.data` (`AI_SEARCH_HISTORY_BACKEND=local`), with optional BigQuery mode configurable via `app.config.historyBackend=bigquery`.

### Troubleshooting
- **`GEMINI_API_KEY is not set` / `GOOGLE_MAPS_API_KEY is not set`:** Ensure both keys are set in your `.env` file or exported in your shell before running `./scripts/run_k8s_local.sh up`.
- **Port already in use during `kubectl port-forward`:** Stop any local Docker Compose observability containers (`docker compose -f docker-compose.observability.yml down`) or choose a different local port (e.g., `8503:8080`).
- **Image changes not reflected:** Run `./scripts/run_k8s_local.sh up` (without `--no-build`) to rebuild `ai-search-journey-lab:local`, reload it into `kind`, and roll the deployment.

---

## 14. Google Cloud Deployment

The repository provides repeatable automation scripts for deployment to **Google Cloud Run**.

### 1. One-Time Infrastructure Bootstrap
Enables GCP APIs, creates an Artifact Registry repository, provisions a dedicated runtime service account (`ai-search-journey-runner`), and sets up Secret Manager placeholders:

```bash
./scripts/bootstrap_gcp.sh
```

Add your production API keys to Secret Manager:
```bash
echo -n "YOUR_GEMINI_API_KEY" | gcloud secrets versions add gemini-api-key --data-file=- --project=ai-search-journey-lab
echo -n "YOUR_GOOGLE_MAPS_API_KEY" | gcloud secrets versions add google-maps-api-key --data-file=- --project=ai-search-journey-lab
```

### 2. Deploy or Update
Builds the `linux/amd64` container image using Docker Buildx, pushes to Artifact Registry, deploys to Cloud Run with Secret Manager mounting, and runs a health check:

```bash
./scripts/deploy_cloud_run.sh
```

### 3. BigQuery Bootstrap (V3 AI Visibility)
To initialize or preview BigQuery schema tables and control locks for persistent AI Visibility tracking (auto-derives project from active `gcloud` config, with optional `--project` override):

```bash
# Dry run (previews planned actions and DDL without executing changes):
./scripts/bootstrap_bigquery_v3.sh

# Or with explicit project / dataset overrides:
./scripts/bootstrap_bigquery_v3.sh --project YOUR_PROJECT_ID --dataset ai_search_journey_v3 --location US

# Apply schema setup and verify tables:
./scripts/bootstrap_bigquery_v3.sh --apply
```

### 4. Safe Cleanup
Removes the Cloud Run service and Artifact Registry container images while preserving secrets, the repository, and the service account:

```bash
# Interactive confirmation:
./scripts/delete_cloud_run.sh

# Non-interactive:
./scripts/delete_cloud_run.sh --yes
```

---

## 15. Design Principles

1. **Transparent over Magical:** Every intermediate artifact—intent, fan-outs, executed queries, raw evidence, and constraint evaluations—is preserved and inspectable.
2. **Evidence before Explanation:** Rationales cite specific structured fields or web sources before generating prose.
3. **Deterministic Decisions:** Scoring, constraint matching, distance, and ranking are strictly deterministic. LLMs do not pick the winner.
4. **Unknown is Not Failure:** Absence of web confirmation for qualitative attributes does not disqualify legitimate local businesses.
5. **Preserve Provenance:** All evidence maintains its exact source identifier and retrieval task origin.
6. **Separate Planning from Retrieval:** Planning query generation is decoupled from API tool execution.
7. **Agents Only Where Reasoning is Needed:** LLMs are applied for semantic parsing, dynamic fan-out planning, and synthesis—not for table joins, filtering, or scoring.

---

## 16. Current Scope & Limitations

- **Educational & Architectural Reference:** Designed to explain AI search mechanics; does not replicate Google Search internal infrastructure or Google AI Mode.
- **Dynamic Retrieval Variance:** Live Places and web search results reflect real-time web state and may vary across queries.
- **Qualitative Signal Sparsity:** Attributes such as "quiet atmosphere" or "large group tables" may remain `UNKNOWN` when web sources lack explicit commentary.
- **Operating Hours Context:** Opening hours evaluation checks regular weekly schedule data; explicit holiday/date schedules require dedicated date context.
- **Canonical Universe:** The current implementation uses Google Places candidates as the canonical venue universe, with Google Search providing supporting qualitative evidence.

---

## 17. Future Research & Extensions

- **Benchmark & Evaluation Suite:** Systematic accuracy and latency benchmarking against diverse query sets.
- **Parallel Retrieval Optimization:** Asynchronous execution of fan-out tool calls to minimize total journey latency.
- **Expanded Location Tasks:** Support for route-based and multi-stop discovery journeys.
- **Search Journey Optimization (SJO):** Empirical analysis of how structured entity data influences AI search retrieval and citation visibility.

---

## 18. Contributing

Contributions, feedback, and experiment ideas are welcome!

Please refer to the complete [Contributing Guide](https://github.com/hastimal/ai-search-journey-lab/blob/main/CONTRIBUTING.md) for step-by-step instructions on:
- Prerequisites and environment setup
- Running the Streamlit Journey Inspector and CLI demos locally
- Running tests (`pytest`), linter (`ruff`), and static type checks (`mypy`)
- Docker workflows and observability setup
- Branch naming, commit messages, and Pull Request guidelines
- Troubleshooting and documentation guidelines
- Adding Search Journey regression cases ([`evals/README.md`](https://github.com/hastimal/ai-search-journey-lab/blob/main/evals/README.md))

Quick contribution workflow:
1. Fork the repository and create a feature branch (`feature/<name>`, `fix/<name>`, or `docs/<name>`).
2. Implement your changes and verify quality checks:
   ```bash
   python -m pytest -v && python -m ruff check . && python -m mypy src
   ```
3. Submit a Pull Request referencing the related issue.

---

## 19. Author

**Hastimal Jangid**  
*Cloud, Data & AI Architect | Researcher | IEEE Senior Member*

- **Website:** [hastimal.github.io](https://hastimal.github.io)
- **GitHub:** [@hastimal](https://github.com/hastimal)
- **LinkedIn:** [Hastimal Jangid](https://www.linkedin.com/in/hastimaljangid/)

## 20. Contributors

Contributions are welcome. Contributors are recognized through merged pull requests and the repository’s GitHub contributor graph.

- [Harsh Jangid](https://github.com/harshjangid1015) — OpenTelemetry and observability (V5)

See the full contributor history on [GitHub](https://github.com/hastimal/ai-search-journey-lab/graphs/contributors).

---

## 21. License

This project is licensed under the Apache License 2.0. See [LICENSE](https://github.com/hastimal/ai-search-journey-lab/blob/main/LICENSE) for details.

---

## AI Search Journey Lab — 7-Part Article Series

This repository is also documented through a seven-part technical article series covering search journey optimization, grounded local search, AI visibility, agentic analytics, observability, AgentOps, and healthcare discovery.

1. [Search Journey Optimization with Gemini: From Query Fan-Out to Grounded Decisions](https://dev.to/hjangid/search-journey-optimization-with-gemini-from-query-fan-out-to-grounded-decisions-3f99) — Published
2. [Building Grounded Local Search with Gemini and Google Maps on Google Cloud](https://dev.to/hjangid/building-grounded-local-search-with-gemini-and-google-maps-on-google-cloud-53lm) — Published
3. [Building an AI Search Visibility & Brand Analyzer with Gemini, BigQuery, and Google Search Grounding](https://dev.to/hjangid/building-an-ai-search-visibility-brand-analyzer-with-gemini-bigquery-and-google-search-grounding-286g) — Published
4. [Building an AI Visibility Agent with Gemini, Google ADK, MCP, and BigQuery](https://dev.to/hjangid/building-an-ai-visibility-agent-with-gemini-google-adk-mcp-and-bigquery-4jhp) — Published
5. [From Query Fan-Out to Trace: Observing AI Search Journeys with OpenTelemetry](https://dev.to/hjangid/from-query-fan-out-to-trace-observing-ai-search-journeys-with-opentelemetry-3oek) — Published
6. [Building AgentOps for Gemini Agents with Grafana, Tempo, and Prometheus](https://dev.to/hjangid/building-agentops-for-gemini-agents-with-grafana-tempo-and-prometheus-10o2) — Published
7. [From Search to Care: Applying Gemini Search Journeys to Healthcare Discovery](https://dev.to/hjangid/from-search-to-care-applying-gemini-search-journeys-to-healthcare-discovery-3h05) — Published
