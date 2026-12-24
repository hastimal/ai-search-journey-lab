"""Command-line interface for AI Search Journey Lab.

The CLI is the primary entry point for packaged installs (``ai-search-journey-lab``). It does not
import Streamlit: ``run`` launches the Streamlit app in a separate process.
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import textwrap
import time
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Callable, NoReturn, Optional, Sequence

from ai_search_journey import __version__
from ai_search_journey.cli_style import Terminal, shorten_middle
from ai_search_journey.doctor import print_diagnostic_report, run_all_diagnostics
from ai_search_journey.presets import DEFAULT_DEMO_PRESET, DEMO_PRESETS

if TYPE_CHECKING:
    from ai_search_journey.models import (
        ConstraintResult,
        JourneyExecutionTrace,
        JourneyResult,
        JourneyStepTiming,
    )

PROG = "ai-search-journey-lab"
GITHUB_REPO_URL = "https://github.com/hastimal/ai-search-journey-lab"
DEFAULT_STREAMLIT_PORT = 8502
DEFAULT_ADK_PORT = 8000
DEFAULT_EVAL_DATASET = "evals/search_journeys.v1.json"
TAGLINE = "Observable, grounded local search with Gemini, Google Maps, ADK, and OpenTelemetry"

GRAFANA_URL = "http://localhost:3000"
AGENTOPS_DASHBOARD_URL = (
    "http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview"
)
TEMPO_EXPLORE_URL = "http://localhost:3000/explore"
PROMETHEUS_URL = "http://localhost:9090"
OTLP_URL = "http://localhost:4318"

# Single source of truth for command names and summaries (argparse help + styled root help).
COMMANDS: list[tuple[str, str]] = [
    ("run", "Launch the Search Journey Inspector UI (Streamlit)  [alias: ui]"),
    ("demo", "Run a sample search journey right here in the terminal"),
    ("doctor", "Check Python, dependencies, API keys, Docker, and ports"),
    ("eval", "Run the regression dataset and print quality metrics"),
    ("observability", "Manage the local Grafana / Prometheus / Tempo stack"),
    ("adk-web", "Launch the Google ADK Web UI for the search agent"),
    ("info", "Show local URLs and launch commands"),
    ("version", "Show version and environment information"),
]
_COMMAND_HELP = dict(COMMANDS)

EXAMPLES: list[tuple[str, str]] = [
    (f"{PROG} doctor", "check your setup"),
    (f"{PROG} demo", "run the default demo question"),
    (f"{PROG} demo beacon-coffee", "run a named preset (see: demo --list)"),
    (f'{PROG} demo -q "late-night cafe near Times Square"', "ask your own question"),
    (f"{PROG} run --port 8502", "open the Journey Inspector UI"),
    (f"{PROG} eval", "run the offline regression dataset"),
]


# --------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------


def _out() -> Terminal:
    return Terminal(sys.stdout)


def _err() -> Terminal:
    return Terminal(sys.stderr)


def _get_installed_app_path() -> Path:
    """Resolve the installed `ai_search_journey/app.py` path."""
    return Path(__file__).resolve().parent / "app.py"


def _get_installed_agents_parent_dir() -> Path:
    """Resolve the installed parent directory containing `ai_search_journey/adk`."""
    return Path(__file__).resolve().parent.parent


def _check_endpoint(url: str, timeout: float = 2.0) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ai-search-journey-cli"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return bool(200 <= resp.status < 300)
    except Exception:
        return False


def _get_json(url: str, timeout: float = 2.0) -> list[dict[str, object]] | dict[str, object] | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ai-search-journey-cli"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read().decode("utf-8")
            loaded = json.loads(data)
            if isinstance(loaded, (list, dict)):
                return loaded
            return None
    except Exception:
        return None


def _missing_api_keys() -> list[str]:
    """Names of required API keys that are not configured (values are never read out)."""
    from ai_search_journey.config import Settings

    current = Settings()
    missing: list[str] = []
    if not (current.gemini_api_key or "").strip():
        missing.append("GEMINI_API_KEY")
    if not (current.google_maps_api_key or "").strip():
        missing.append("GOOGLE_MAPS_API_KEY")
    return missing


def print_welcome(term: Terminal | None = None) -> None:
    """Print the welcome box shown at the top of `info` and `run`."""
    term = term or _out()
    cwd = shorten_middle(str(Path.cwd()), max(30, min(term.width, 100) - 12))
    term.box(
        [
            f"{term.accent(term.glyphs.mark)} Welcome to "
            f"{term.bold(f'AI Search Journey Lab v{__version__}')}",
            "",
            f"  {term.dim(TAGLINE)}",
            "",
            f"  {term.dim(f'{PROG} --help for commands')}",
            f"  {term.dim(f'cwd: {cwd}')}",
        ]
    )


# --------------------------------------------------------------------------------------------
# info
# --------------------------------------------------------------------------------------------


def print_overview(
    streamlit_port: int = DEFAULT_STREAMLIT_PORT,
    adk_port: int = DEFAULT_ADK_PORT,
) -> None:
    """Print the welcome box, getting-started tips, local URLs, and key status."""
    term = _out()
    app_path = _get_installed_app_path()
    agents_parent = _get_installed_agents_parent_dir()
    compose_exists = Path("docker-compose.observability.yml").is_file()

    print_welcome(term)
    term.line()
    term.line(f" {term.bold('Tips for getting started:')}")
    term.line()
    term.line(f" 1. Run {term.code(f'{PROG} doctor')} to check your keys and setup")
    term.line(f" 2. Run {term.code(f'{PROG} demo')} to try a search journey in the terminal")
    term.line(f" 3. Run {term.code(f'{PROG} run')} to open the Journey Inspector UI")
    term.line()

    term.heading("Local Streamlit App (V1–V5 Journey Inspector)")
    term.branch(
        [
            term.code(f"{PROG} run --port {streamlit_port}"),
            term.dim(f'or: streamlit run "{app_path}" --server.port {streamlit_port}'),
            f"http://localhost:{streamlit_port}",
        ]
    )
    term.line()

    term.heading("Observability Stack (Grafana · Prometheus · Tempo · OpenTelemetry)")
    if compose_exists:
        term.branch([term.code(f"{PROG} observability up")])
    else:
        term.branch(
            [
                term.dim("From a git clone containing docker-compose.observability.yml:"),
                term.code(f"git clone {GITHUB_REPO_URL}.git && cd ai-search-journey-lab"),
                term.code("docker compose -f docker-compose.observability.yml up -d"),
            ]
        )
    term.kv(
        [
            ("Grafana UI", GRAFANA_URL),
            ("AgentOps Dashboard", AGENTOPS_DASHBOARD_URL),
            ("Tempo Explore", TEMPO_EXPLORE_URL),
            ("Prometheus", PROMETHEUS_URL),
            ("OTLP HTTP Receiver", OTLP_URL),
        ]
    )
    term.line()

    term.heading("Google ADK Web UI (Interactive Conversational Root Agent)")
    term.branch(
        [
            term.code(f"{PROG} adk-web --port {adk_port}"),
            term.dim(f'or: adk web "{agents_parent}" --port {adk_port}'),
            f"http://127.0.0.1:{adk_port}",
        ]
    )
    term.line()

    term.heading("Required Environment Variables (.env or shell)")
    try:
        missing = set(_missing_api_keys())
    except Exception:
        missing = {"GEMINI_API_KEY", "GOOGLE_MAPS_API_KEY"}
    rows = [
        (
            name,
            f"{term.fail()} not set" if name in missing else f"{term.ok()} set",
        )
        for name in ("GEMINI_API_KEY", "GOOGLE_MAPS_API_KEY")
    ]
    term.kv(rows, branch=True)
    term.line()


# --------------------------------------------------------------------------------------------
# run / observability
# --------------------------------------------------------------------------------------------


def ensure_observability_stack(compose_file: Path) -> bool:
    """Start and verify the Docker Compose observability stack when available."""
    term = _out()
    if not compose_file.is_file():
        term.line(
            term.dim(
                "docker-compose.observability.yml not found here; skipping the Docker "
                "observability stack (in-memory OpenTelemetry stays active)."
            )
        )
        return False

    if shutil.which("docker") is None:
        term.warning("Docker CLI not found on PATH. Skipping observability containers.")
        return False

    compose_cmd = ["docker", "compose", "-f", str(compose_file)]
    term.heading("Starting observability stack")
    try:
        subprocess.run([*compose_cmd, "up", "-d"], check=True, stdout=subprocess.DEVNULL)
    except Exception as exc:
        term.branch([f"{term.warn()} Could not start Docker Compose stack: {exc}"])
        return False

    deadline = time.time() + 20.0
    grafana_ready = prometheus_ready = tempo_ready = False
    while time.time() < deadline:
        if not grafana_ready and _check_endpoint("http://localhost:3000/api/health"):
            grafana_ready = True
        if not prometheus_ready and _check_endpoint("http://localhost:9090/-/ready"):
            prometheus_ready = True
        if not tempo_ready and _check_endpoint("http://localhost:3200/ready"):
            tempo_ready = True
        if grafana_ready and prometheus_ready and tempo_ready:
            break
        time.sleep(0.5)

    dashboard_found = False
    search_res = _get_json("http://localhost:3000/api/search")
    if isinstance(search_res, list):
        dashboard_found = any(
            isinstance(d, dict) and d.get("uid") == "ai-search-journey-overview"
            for d in search_res
        )

    def mark(ok: bool) -> str:
        return term.ok() if ok else term.fail()

    term.branch(
        [
            f"{mark(grafana_ready)} Grafana  {mark(prometheus_ready)} Prometheus  "
            f"{mark(tempo_ready)} Tempo  {mark(dashboard_found)} Dashboard"
        ]
    )
    return grafana_ready and prometheus_ready and tempo_ready


def run_streamlit_ui(port: int, with_observability: bool = True, headless: bool = False) -> int:
    """Launch the Streamlit Search Journey Inspector UI in a child process."""
    term = _out()
    compose_file = Path("docker-compose.observability.yml")
    if with_observability and compose_file.is_file():
        ensure_observability_stack(compose_file)

    print_welcome(term)
    term.line()
    term.heading("Starting the Search Journey Inspector")
    term.branch([f"http://localhost:{port}", term.dim("Press Ctrl+C to stop.")])
    term.line()

    app_path = _get_installed_app_path()
    env = os.environ.copy()
    env.setdefault("AI_SEARCH_HISTORY_BACKEND", "local")

    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app_path),
        "--server.port",
        str(port),
    ]
    if headless:
        cmd.extend(["--server.headless", "true"])

    try:
        return int(subprocess.call(cmd, env=env))
    except KeyboardInterrupt:
        return 0


def run_adk_web(host: str, port: int, agents_dir: str | None = None) -> int:
    """Launch the Google ADK Web UI targeting the installed or workspace package."""
    term = _out()
    if importlib.util.find_spec("google.adk") is None:
        _err().error(
            "google-adk is not installed.",
            hint='Install it with: pip install "ai-search-journey-lab[v4-agent]"',
        )
        return 1

    target_dir = agents_dir
    if target_dir is None:
        if Path("src/ai_search_journey/adk/agent.py").is_file():
            target_dir = "."
        else:
            target_dir = str(_get_installed_agents_parent_dir())

    adk_bin = shutil.which("adk")
    if adk_bin is None:
        candidate_bin = Path(sys.executable).resolve().parent / "adk"
        if candidate_bin.is_file():
            adk_bin = str(candidate_bin)

    if adk_bin is None:
        _err().error(
            "Could not find the `adk` executable on PATH.",
            hint="Activate your virtual environment, or install google-adk.",
        )
        return 1

    term.heading("Starting Google ADK Web UI")
    term.branch([f"http://{host}:{port}", term.dim(f"agents dir: {target_dir}")])
    cmd = [adk_bin, "web", target_dir, "--host", host, "--port", str(port)]
    try:
        return int(subprocess.call(cmd))
    except KeyboardInterrupt:
        return 0


def run_observability_command(action: str) -> int:
    """Manage or print instructions for the local Docker Compose observability stack."""
    term = _out()
    compose_file = Path("docker-compose.observability.yml")
    if action == "info" or not compose_file.is_file():
        if action != "info" and not compose_file.is_file():
            _err().error(
                "docker-compose.observability.yml is not in the current directory.",
                hint=(
                    f"Clone the repository first: git clone {GITHUB_REPO_URL}.git "
                    "&& cd ai-search-journey-lab"
                ),
            )
            return 1
        print_overview()
        return 0

    if shutil.which("docker") is None:
        _err().error("Docker CLI is not installed or not on PATH.")
        return 1

    if action == "up":
        ensure_observability_stack(compose_file)
        return 0
    if action == "down":
        term.heading("Stopping observability stack")
        return int(subprocess.call(["docker", "compose", "-f", str(compose_file), "down"]))
    if action == "status":
        services = [
            ("Grafana", "http://localhost:3000/api/health", GRAFANA_URL),
            ("Prometheus", "http://localhost:9090/-/ready", PROMETHEUS_URL),
            ("Tempo", "http://localhost:3200/ready", "http://localhost:3200"),
        ]
        term.heading("Observability status")
        lines = []
        for name, probe, url in services:
            up = _check_endpoint(probe)
            state = (
                f"{term.ok()} {term.green('UP')}  " if up else f"{term.fail()} {term.red('DOWN')}"
            )
            lines.append(f"{state}  {name:<11} {term.dim(url)}")
        term.branch(lines)
        return 0
    return 0


# --------------------------------------------------------------------------------------------
# version
# --------------------------------------------------------------------------------------------


def run_version() -> int:
    """Print the installed version plus runtime details."""
    term = _out()
    term.line(f"{PROG} {__version__}")
    term.kv(
        [
            ("Python", platform.python_version()),
            ("Platform", platform.platform(terse=True)),
            ("Package", str(Path(__file__).resolve().parent)),
        ],
        indent=2,
    )
    return 0


# --------------------------------------------------------------------------------------------
# demo
# --------------------------------------------------------------------------------------------

StepCallback = Callable[[Optional["JourneyStepTiming"], "JourneyExecutionTrace"], None]


async def _run_journey(question: str, on_step_update: StepCallback) -> JourneyResult:
    """Run one live search journey (imports the agent lazily; it is heavy)."""
    from ai_search_journey.adk.agent import SearchJourneyAgent, _sync_runtime_environment

    _sync_runtime_environment()
    return await SearchJourneyAgent().run(question, on_step_update=on_step_update)


def _list_presets() -> int:
    term = _out()
    term.heading("Demo presets")
    rows = []
    for key, (label, _question) in DEMO_PRESETS.items():
        default = term.dim(" (default)") if key == DEFAULT_DEMO_PRESET else ""
        rows.append((key, f"{label}{default}"))
    term.kv(rows, branch=True)
    term.line()
    term.line(
        term.dim(f'  Run one with: {PROG} demo <preset>    or ask your own: {PROG} demo -q "..."')
    )
    return 0


def _constraint_badge(term: Terminal, result: ConstraintResult) -> str:
    status = result.status.value
    name = result.constraint.replace(" (Preference)", "")
    if status == "supported":
        return f"{term.ok()} {name}"
    if status == "not_satisfied":
        return f"{term.fail()} {name}"
    return f"{term.unknown()} {term.dim(name)}"


def _render_journey(term: Terminal, result: JourneyResult, elapsed: float) -> None:
    intent = result.intent
    term.line()
    term.heading("Intent")
    facts = [
        ("category", intent.category),
        ("near", intent.reference_location),
        ("group size", str(intent.group_size) if intent.group_size else None),
        ("open after", intent.open_after),
        ("must have", ", ".join(intent.hard_constraints) or None),
        ("nice to have", ", ".join(intent.preferences) or None),
    ]
    term.branch([term.dim(", ".join(t.value for t in intent.intent_types) or "unclassified")])
    term.kv([(k, v) for k, v in facts if v])

    term.line()
    term.heading(f"Query fan-out ({len(result.fanout)} tasks)")
    term.branch(
        [
            f"{term.accent(q.task_id or '-')} {term.dim(f'[{q.tool.value}]')} {q.query}"
            for q in result.fanout
        ]
        or [term.dim("no tasks")]
    )

    term.line()
    top = result.ranking[:3]
    term.heading(f"Top {len(top)} of {len(result.ranking)} candidates")
    if not top:
        term.branch([term.dim("No candidates matched.")])
    rows: list[str] = []
    for rc in top:
        cand = rc.candidate
        details = [f"score {rc.score:.1f}"]
        if rc.distance_miles is not None:
            details.append(f"{rc.distance_miles:.1f} mi")
        if cand.rating is not None:
            reviews = f" ({cand.user_rating_count:,})" if cand.user_rating_count else ""
            details.append(f"{cand.rating}★{reviews}")
        sep = f" {term.glyphs.sep} "
        rows.append(
            f"{term.accent(f'{rc.rank}.')} {term.bold(cand.name)}  {term.dim(sep.join(details))}"
        )
        badges = "  ".join(_constraint_badge(term, cr) for cr in rc.constraint_results)
        if badges:
            rows.append(f"   {badges}")
    if rows:
        term.branch(rows)

    answer = result.answer
    term.line()
    term.heading("Answer")
    if answer is None:
        term.branch([term.dim("Grounded answer unavailable (see the step log above).")])
    else:
        width = max(40, min(term.width, 100) - 8)
        term.branch(textwrap.wrap(answer.summary, width) or [""])
        if answer.citations:
            term.line(f"     {term.dim(f'{len(answer.citations)} citations')}")

    term.line()
    term.line(
        term.dim(
            f"  Done in {elapsed:.1f}s. Explore every step in the UI: {PROG} run"
        )
    )


def short_error(message: str, limit: int = 160) -> str:
    """Collapse a raw API error to one readable line (drops embedded JSON payloads).

    e.g. "...request failed: 429 RESOURCE_EXHAUSTED. {'error': {...}}"
      -> "...request failed: 429 RESOURCE_EXHAUSTED"
    """
    text = re.sub(r"\s+", " ", message).strip()
    for marker in (" {", ". {", " [{"):
        cut = text.find(marker)
        if cut > 0:
            text = text[:cut]
    text = text.rstrip(" .:")
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _journey_error_hint(message: str) -> str:
    if "503" in message or "UNAVAILABLE" in message:
        return (
            "Gemini is overloaded right now. Retry in a moment, or try another model, "
            "e.g. set GEMINI_MODEL=gemini-3.5-flash in .env."
        )
    if "429" in message or "RESOURCE_EXHAUSTED" in message:
        return "Gemini quota exceeded. Wait for the quota to reset or enable billing."
    if "API key" in message or "401" in message or "403" in message:
        return f"Check your API keys with: {PROG} doctor"
    return f"Run {PROG} doctor to check your environment."


def run_demo(
    preset: str | None = None,
    *,
    question: str | None = None,
    list_presets: bool = False,
    as_json: bool = False,
) -> int:
    """Run one live search journey in the terminal and print a compact summary."""
    if list_presets:
        return _list_presets()

    err = _err()
    if question is None:
        key = preset or DEFAULT_DEMO_PRESET
        question = DEMO_PRESETS[key][1]
    question = question.strip()
    if not question:
        err.error("The question is empty.")
        return 2

    missing = _missing_api_keys()
    if missing:
        err.error(
            f"Missing {' and '.join(missing)}.",
            hint=f"Add them to .env (see .env.example), then check with: {PROG} doctor",
        )
        return 1

    term = Terminal(sys.stderr) if as_json else _out()
    term.line(f"{term.dim(term.glyphs.prompt)} {question}")
    term.line()
    term.heading("Running search journey")

    printed: set[str] = set()

    def on_step(step: JourneyStepTiming | None, _trace: JourneyExecutionTrace) -> None:
        if step is None or step.key in printed or step.status.value not in {"completed", "failed"}:
            return
        printed.add(step.key)
        duration = f"{step.duration_seconds:.1f}s" if step.duration_seconds is not None else ""
        if step.status.value == "completed":
            detail = f"  {term.dim(step.detail)}" if step.detail else ""
            line = f"{term.ok()} {step.label} {term.dim(duration)}{detail}"
        else:
            error = short_error(step.error or "")
            line = f"{term.fail()} {step.label} {term.dim(duration)}  {term.red(error)}"
        indent = "  " + term.dim(term.glyphs.branch) + "  " if len(printed) == 1 else "     "
        term.line(f"{indent}{line}")

    started = time.perf_counter()
    try:
        result = asyncio.run(_run_journey(question, on_step))
    except KeyboardInterrupt:
        err.line()
        err.warning("Interrupted.")
        return 130
    except Exception as exc:
        raw = str(exc)
        err.line()
        err.error(short_error(raw), hint=_journey_error_hint(raw))
        return 1

    if as_json:
        print(result.model_dump_json(indent=2))
        return 0
    _render_journey(term, result, time.perf_counter() - started)
    return 0


# --------------------------------------------------------------------------------------------
# eval
# --------------------------------------------------------------------------------------------


def run_evaluation(
    dataset: str = DEFAULT_EVAL_DATASET,
    *,
    live: bool = False,
    case_ids: Sequence[str] | None = None,
    json_path: str | None = None,
) -> int:
    """Run the regression dataset; return 0 when every evaluated case passes."""
    from ai_search_journey.evaluation import format_report, run_dataset, to_json

    dataset_path = Path(dataset)
    if not dataset_path.is_file():
        _err().error(
            f"Dataset not found: {dataset_path}",
            hint="Run this from the repository root, or pass --dataset PATH.",
        )
        return 2

    live_runner = None
    if live:
        from ai_search_journey.adk.agent import SearchJourneyAgent, _sync_runtime_environment

        _sync_runtime_environment()
        live_runner = SearchJourneyAgent().run

    report = asyncio.run(
        run_dataset(
            dataset_path,
            live_runner=live_runner,
            case_ids=set(case_ids) if case_ids else None,
        )
    )
    if json_path == "-":
        print(to_json(report))
    else:
        print(format_report(report))
        if json_path:
            Path(json_path).write_text(to_json(report), encoding="utf-8")
            print(f"\nJSON report written to {json_path}")
    return 0 if report.passed else 1


# --------------------------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------------------------


class _StyledParser(argparse.ArgumentParser):
    """ArgumentParser with styled errors and 'did you mean' suggestions for commands."""

    def error(self, message: str) -> NoReturn:
        err = _err()
        hint = f"Run {self.prog} --help for usage."
        match = re.search(r"invalid choice: '([^']+)'", message)
        if match:
            bad = match.group(1)
            names = [name for name, _ in COMMANDS] + ["ui"]
            close = difflib.get_close_matches(bad, names, n=1)
            message = f"Unknown command '{bad}'."
            if close:
                hint = f"Did you mean: {PROG} {close[0]}?   (all commands: {PROG} --help)"
        err.error(message, hint=hint)
        self.exit(2)


class _RootParser(_StyledParser):
    """Root parser whose --help is a styled overview of every command."""

    def format_help(self) -> str:
        from io import StringIO

        buffer = StringIO()
        target = Terminal(
            buffer,
            color=Terminal(sys.stdout).color,
            unicode=Terminal(sys.stdout).glyphs.mark != "*",
        )
        t = target
        t.line(
            f"{t.accent(t.glyphs.mark)} {t.bold('AI Search Journey Lab')} "
            f"{t.dim(f'v{__version__}')}"
        )
        t.line(f"  {t.dim(TAGLINE)}")
        t.line()
        t.line(f"{t.bold('Usage:')} {PROG} [command] [options]")
        t.line(t.dim(f"       Running {PROG} with no command launches the UI (same as `run`)."))
        t.line()
        t.line(t.bold("Commands:"))
        width = max(len(name) for name, _ in COMMANDS)
        for name, summary in COMMANDS:
            t.line(f"  {t.accent(name.ljust(width))}  {summary}")
        t.line()
        t.line(t.bold("Options:"))
        options = [
            ("-h, --help", "Show this help (or `<command> --help` for a command)"),
            ("--version", "Print the version and exit"),
            ("--info", "Same as the `info` command"),
            (
                "--port PORT",
                f"UI port when launching without a command (default {DEFAULT_STREAMLIT_PORT})",
            ),
            ("--no-observability", "Do not auto-start the Docker observability stack"),
            ("--headless", "Run Streamlit without opening a browser"),
        ]
        owidth = max(len(o) for o, _ in options)
        for opt, desc in options:
            t.line(f"  {opt.ljust(owidth)}  {t.dim(desc)}")
        t.line()
        t.line(t.bold("Examples:"))
        ewidth = max(len(e) for e, _ in EXAMPLES)
        for example, desc in EXAMPLES:
            t.line(f"  {example.ljust(ewidth)}  {t.dim('# ' + desc)}")
        return buffer.getvalue()


def _add_ui_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_STREAMLIT_PORT,
        help=f"Streamlit port (default: {DEFAULT_STREAMLIT_PORT}).",
    )
    parser.add_argument(
        "--no-observability",
        action="store_true",
        help="Do not auto-start Docker Compose observability containers.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run Streamlit in headless mode (no browser).",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = _RootParser(prog=PROG, description=TAGLINE)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--info",
        action="store_true",
        help="Print commands and local URLs for Streamlit, Observability, and ADK Web UI.",
    )
    _add_ui_options(parser)

    subparsers = parser.add_subparsers(
        dest="command", parser_class=_StyledParser, metavar="<command>"
    )

    def add(
        name: str, *, aliases: Sequence[str] = (), epilog: str | None = None
    ) -> argparse.ArgumentParser:
        summary = _COMMAND_HELP[name].split("  [")[0]
        return subparsers.add_parser(
            name,
            aliases=list(aliases),
            help=summary,
            description=summary,
            epilog=epilog,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )

    add("info")

    run_parser = add("run", aliases=["ui"])
    _add_ui_options(run_parser)

    demo_parser = add(
        "demo",
        epilog=f"Needs GEMINI_API_KEY and GOOGLE_MAPS_API_KEY. Check them with: {PROG} doctor",
    )
    demo_parser.add_argument(
        "preset",
        nargs="?",
        choices=list(DEMO_PRESETS),
        metavar="PRESET",
        help=f"Demo preset to run (default: {DEFAULT_DEMO_PRESET}). See --list.",
    )
    demo_parser.add_argument(
        "-q", "--question", default=None, help="Ask your own question instead of a preset."
    )
    demo_parser.add_argument(
        "--list", dest="list_presets", action="store_true", help="List demo presets and exit."
    )
    demo_parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Print the full journey result as JSON (progress goes to stderr).",
    )

    doctor_parser = add("doctor")
    doctor_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Display extended diagnostic information.",
    )

    eval_parser = add("eval")
    eval_parser.add_argument(
        "--dataset",
        default=DEFAULT_EVAL_DATASET,
        help=f"Path to a regression dataset JSON file (default: {DEFAULT_EVAL_DATASET}).",
    )
    eval_parser.add_argument(
        "--live",
        action="store_true",
        help="Run every case against live Gemini/Google APIs (needs API keys). "
        "Default: only offline, fixture-backed cases.",
    )
    eval_parser.add_argument(
        "--case",
        action="append",
        dest="cases",
        default=None,
        help="Only run this case ID (repeatable).",
    )
    eval_parser.add_argument(
        "--json",
        dest="json_path",
        default=None,
        help="Also write the machine-readable report to this path ('-' for stdout only).",
    )

    obs_parser = add("observability")
    obs_parser.add_argument(
        "action",
        nargs="?",
        default="info",
        choices=["info", "up", "down", "status"],
        help="Observability action: info (default), up, down, or status.",
    )

    adk_parser = add("adk-web")
    adk_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host for ADK Web UI (default: 127.0.0.1).",
    )
    adk_parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_ADK_PORT,
        help=f"Port for ADK Web UI (default: {DEFAULT_ADK_PORT}).",
    )
    adk_parser.add_argument(
        "--agents-dir",
        default=None,
        help="Optional explicit agents directory for `adk web`.",
    )

    add("version")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for `ai-search-journey-lab`."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.info or args.command == "info":
        print_overview()
        return 0

    if args.command in ("run", "ui"):
        return run_streamlit_ui(
            port=args.port,
            with_observability=not args.no_observability,
            headless=args.headless,
        )

    if args.command == "demo":
        return run_demo(
            args.preset,
            question=args.question,
            list_presets=args.list_presets,
            as_json=args.as_json,
        )

    if args.command == "adk-web":
        return run_adk_web(
            host=args.host,
            port=args.port,
            agents_dir=args.agents_dir,
        )

    if args.command == "observability":
        return run_observability_command(args.action)

    if args.command == "doctor":
        return print_diagnostic_report(run_all_diagnostics())

    if args.command == "eval":
        return run_evaluation(
            dataset=args.dataset,
            live=args.live,
            case_ids=args.cases,
            json_path=args.json_path,
        )

    if args.command == "version":
        return run_version()

    # No command: launch the Journey Inspector UI (same as `run`).
    return run_streamlit_ui(
        port=args.port,
        with_observability=not args.no_observability,
        headless=args.headless,
    )


if __name__ == "__main__":
    raise SystemExit(main())
