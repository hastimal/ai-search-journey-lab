# Command-Line Interface

`ai-search-journey-lab` is the main entry point for packaged installs. It is installed with the
package (`pip install ai-search-journey-lab`, or run it without installing via
`uvx ai-search-journey-lab`).

```text
$ ai-search-journey-lab --help
✦ AI Search Journey Lab v2.0.1
  Observable, grounded local search with Gemini, Google Maps, ADK, and OpenTelemetry

Usage: ai-search-journey-lab [command] [options]
       Running ai-search-journey-lab with no command launches the UI (same as `run`).

Commands:
  run            Launch the Search Journey Inspector UI (Streamlit)  [alias: ui]
  demo           Run a sample search journey right here in the terminal
  doctor         Check Python, dependencies, API keys, Docker, and ports
  eval           Run the regression dataset and print quality metrics
  observability  Manage the local Grafana / Prometheus / Tempo stack
  adk-web        Launch the Google ADK Web UI for the search agent
  info           Show local URLs and launch commands
  version        Show version and environment information
```

Every command has its own help: `ai-search-journey-lab <command> --help`.

## Commands

| Command | What it does | Needs API keys |
|---|---|---|
| `run [--port N] [--headless] [--no-observability]` | Launches the Streamlit Journey Inspector (default port 8502). Starts the Docker observability stack first when `docker-compose.observability.yml` is in the current folder. `ui` is an alias. Running with no command does the same. | for searches in the UI |
| `demo [PRESET] [-q QUESTION] [--list] [--json]` | Runs one full search journey in the terminal: live step progress, then the extracted intent, fan-out tasks, top 3 candidates with constraint status (`✓` supported, `?` unknown, `✗` not satisfied), and the grounded answer. `--json` prints the full `JourneyResult` (progress goes to stderr). | yes |
| `doctor` | Checks Python, dependencies, API keys (masked), BigQuery, Docker, ports, and file permissions. Exits 1 on critical failures. | no |
| `eval [--live] [--case ID] [--json PATH]` | Runs the regression dataset. See [evaluation.md](evaluation.md). | only with `--live` |
| `observability [info\|up\|down\|status]` | Manages the local Grafana / Prometheus / Tempo stack (needs a git clone and Docker). | no |
| `adk-web [--host H] [--port N]` | Launches the Google ADK Web UI for the search agent. | yes |
| `info` | Welcome screen with getting-started tips, local URLs, and whether your keys are set. | no |
| `version` | Prints the version, then the Python version, platform, and package location. `--version` prints the version only. | no |

## Examples

```bash
ai-search-journey-lab doctor                         # check your setup first
ai-search-journey-lab demo --list                    # show demo presets
ai-search-journey-lab demo                           # run the default preset (Geekdom coffee)
ai-search-journey-lab demo beacon-coffee             # run a named preset
ai-search-journey-lab demo -q "late-night cafe near Times Square"
ai-search-journey-lab demo --json > journey.json     # machine-readable result
ai-search-journey-lab run --port 8502                # open the Journey Inspector UI
ai-search-journey-lab eval                           # offline regression dataset
```

`demo` output looks like this:

```text
> Find a coffee shop near Geekdom San Antonio for 6 people to work together, ...

● Running search journey
  ⎿  ✓ Understanding intent 1.2s
     ✓ Planning query fan-out 0.9s  4 tasks
     ...

● Top 3 of 4 candidates
  ⎿  1. Halcyon Southtown  score 98.6 · 1.1 mi · 4.4★ (2,500)
        ✓ Category: coffee shop  ✓ Open after 20:00  ✓ Group size 6  ? quiet  ✓ suitable for working
     2. Commonwealth Coffeehouse  score 87.3 · 0.3 mi · 4.7★ (900)
        ...
```

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | The command ran but failed (e.g. missing API keys, a Gemini/Maps error, `doctor` found critical failures, an `eval` case failed) |
| `2` | Usage error: unknown command or option (with a "Did you mean …?" suggestion), or a missing dataset file |
| `130` | Interrupted with Ctrl+C |

## Output and colors

Output is styled only when writing to an interactive terminal. Set `NO_COLOR=1` to turn colors
off, or `FORCE_COLOR=1` to force them (e.g. in CI logs). When the output encoding cannot show
Unicode box-drawing characters, the CLI falls back to plain ASCII, so piping and redirecting
output is safe.

## Design notes

- `ai_search_journey/cli.py` holds the commands; `ai_search_journey/cli_style.py` holds the
  dependency-free terminal styling (colors, boxes, status lines).
- The CLI never imports Streamlit. `run` starts the Streamlit app in a separate process, and a
  test checks that importing the CLI leaves `streamlit` unloaded.
- Demo questions live in `ai_search_journey/presets.py`, shared by the CLI and the Streamlit
  app's "Quick Demo Presets".
- The existing scripts in `scripts/` keep working unchanged.
