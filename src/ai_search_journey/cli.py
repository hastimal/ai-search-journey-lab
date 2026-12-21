"""Command-line interface for AI Search Journey Lab."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Sequence

from ai_search_journey import __version__
from ai_search_journey.doctor import print_diagnostic_report, run_all_diagnostics

GITHUB_REPO_URL = "https://github.com/hastimal/ai-search-journey-lab"
DEFAULT_STREAMLIT_PORT = 8502
DEFAULT_ADK_PORT = 8000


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


def print_overview(
    streamlit_port: int = DEFAULT_STREAMLIT_PORT,
    adk_port: int = DEFAULT_ADK_PORT,
) -> None:
    """Print clear commands and local URLs for Streamlit, Observability, and ADK Web UI."""
    app_path = _get_installed_app_path()
    agents_parent = _get_installed_agents_parent_dir()
    compose_exists = Path("docker-compose.observability.yml").is_file()

    print("==========================================================================")
    print(f"🔍 AI Search Journey Lab v{__version__}")
    print("==========================================================================")
    print("\n1️⃣  Local Streamlit App (V1–V5 Journey Inspector)")
    print("   Launch command:")
    print(f"     ai-search-journey-lab ui --port {streamlit_port}")
    print(f"     # or: streamlit run \"{app_path}\" --server.port {streamlit_port}")
    print("   Local URL:")
    print(f"     http://localhost:{streamlit_port}")

    print("\n2️⃣  Observability Stack (Grafana · Prometheus · Tempo · OpenTelemetry)")
    print("   Launch command (from a git clone containing docker-compose.observability.yml):")
    if compose_exists:
        print("     ai-search-journey-lab observability up")
    else:
        print(f"     git clone {GITHUB_REPO_URL}.git && cd ai-search-journey-lab")
    print("     docker compose -f docker-compose.observability.yml up -d")
    print("   Local URLs:")
    print("     Grafana UI:         http://localhost:3000")
    print(
        "     AgentOps Dashboard: "
        "http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview"
    )
    print("     Tempo Explore:      http://localhost:3000/explore")
    print("     Prometheus:         http://localhost:9090")
    print("     OTLP HTTP Receiver: http://localhost:4318")

    print("\n3️⃣  Google ADK Web UI (Interactive Conversational Root Agent)")
    print("   Launch command:")
    print(f"     ai-search-journey-lab adk-web --port {adk_port}")
    print(f"     # or: adk web \"{agents_parent}\" --port {adk_port}")
    print("   Local URL:")
    print(f"     http://127.0.0.1:{adk_port}")

    print("\n🔑 Required Environment Variables (.env or shell):")
    print("     GEMINI_API_KEY=<your_gemini_api_key>")
    print("     GOOGLE_MAPS_API_KEY=<your_google_maps_api_key>")
    print("==========================================================================\n")


def ensure_observability_stack(compose_file: Path) -> bool:
    """Start and verify the Docker Compose observability stack when available."""
    if not compose_file.is_file():
        print(
            "ℹ️  docker-compose.observability.yml not found in current directory. "
            "Skipping Docker observability auto-start (in-memory OpenTelemetry remains active)."
        )
        return False

    if shutil.which("docker") is None:
        print("⚠️  Docker CLI not found on PATH. Skipping observability container startup.")
        return False

    compose_cmd = ["docker", "compose", "-f", str(compose_file)]
    print("🐳 Ensuring local observability stack is running...")
    try:
        subprocess.run([*compose_cmd, "up", "-d"], check=True, stdout=subprocess.DEVNULL)
    except Exception as exc:
        print(f"⚠️  Warning: Could not start Docker Compose observability stack: {exc}")
        return False

    print("⏳ Waiting for Grafana, Prometheus, and Tempo endpoints...")
    deadline = time.time() + 20.0
    grafana_ready = False
    prometheus_ready = False
    tempo_ready = False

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

    print(
        f"✓ Observability Ready: Grafana={grafana_ready}, Prometheus={prometheus_ready}, "
        f"Tempo={tempo_ready}, Dashboard={dashboard_found}"
    )
    return grafana_ready and prometheus_ready and tempo_ready


def run_streamlit_ui(port: int, with_observability: bool = True, headless: bool = False) -> int:
    """Launch the Streamlit Search Journey Inspector UI."""
    compose_file = Path("docker-compose.observability.yml")
    if with_observability and compose_file.is_file():
        ensure_observability_stack(compose_file)

    print_overview(streamlit_port=port)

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
    if importlib.util.find_spec("google.adk") is None:
        print(
            "⚠️  google-adk is not installed. Install with:\n"
            "     pip install \"ai-search-journey-lab[v4-agent]\"",
            file=sys.stderr,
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
        print(
            "⚠️  Could not locate the `adk` CLI executable on PATH. "
            "Try running within your virtual environment or install `google-adk`.",
            file=sys.stderr,
        )
        return 1

    print(f"🚀 Starting Google ADK Web UI at http://{host}:{port} (agents_dir={target_dir})...")
    cmd = [adk_bin, "web", target_dir, "--host", host, "--port", str(port)]
    try:
        return int(subprocess.call(cmd))
    except KeyboardInterrupt:
        return 0


def run_observability_command(action: str) -> int:
    """Manage or print instructions for the local Docker Compose observability stack."""
    compose_file = Path("docker-compose.observability.yml")
    if action == "info" or not compose_file.is_file():
        if action != "info" and not compose_file.is_file():
            print(
                "⚠️  docker-compose.observability.yml is not present in the current directory.\n"
                f"   Clone the repository to run the Docker Compose stack:\n"
                f"     git clone {GITHUB_REPO_URL}.git && cd ai-search-journey-lab\n"
                "     docker compose -f docker-compose.observability.yml up -d\n"
            )
            return 1
        print_overview()
        return 0

    if shutil.which("docker") is None:
        print("⚠️  Docker CLI is not installed or not on PATH.", file=sys.stderr)
        return 1

    if action == "up":
        ensure_observability_stack(compose_file)
        return 0
    if action == "down":
        return int(
            subprocess.call(["docker", "compose", "-f", str(compose_file), "down"])
        )
    if action == "status":
        grafana_ok = _check_endpoint("http://localhost:3000/api/health")
        prom_ok = _check_endpoint("http://localhost:9090/-/ready")
        tempo_ok = _check_endpoint("http://localhost:3200/ready")
        print(
            f"Observability Status: Grafana={'UP' if grafana_ok else 'DOWN'} "
            f"(http://localhost:3000), "
            f"Prometheus={'UP' if prom_ok else 'DOWN'} (http://localhost:9090), "
            f"Tempo={'UP' if tempo_ok else 'DOWN'} (http://localhost:3200)"
        )
        return 0
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="ai-search-journey-lab",
        description=(
            "AI Search Journey Lab — Observable multi-step AI search workflow using Gemini, "
            "Google Search Grounding, Google Places, ADK, MCP, and OpenTelemetry."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--info",
        action="store_true",
        help="Print commands and local URLs for Streamlit, Observability, and ADK Web UI.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_STREAMLIT_PORT,
        help=f"Port for default Streamlit launch (default: {DEFAULT_STREAMLIT_PORT}).",
    )
    parser.add_argument(
        "--no-observability",
        action="store_true",
        help="Skip auto-starting Docker Compose observability stack when launching UI.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run Streamlit in headless server mode.",
    )

    subparsers = parser.add_subparsers(dest="command")

    # info
    subparsers.add_parser(
        "info",
        help="Print local launch commands and URLs for Streamlit, Observability, and ADK Web UI.",
    )

    # ui
    ui_parser = subparsers.add_parser(
        "ui",
        help="Launch the local Streamlit Search Journey Inspector UI.",
    )
    ui_parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_STREAMLIT_PORT,
        help=f"Streamlit port (default: {DEFAULT_STREAMLIT_PORT}).",
    )
    ui_parser.add_argument(
        "--no-observability",
        action="store_true",
        help="Do not auto-start Docker Compose observability containers.",
    )
    ui_parser.add_argument(
        "--headless",
        action="store_true",
        help="Run Streamlit in headless mode.",
    )

    # adk-web
    adk_parser = subparsers.add_parser(
        "adk-web",
        help="Launch the Google ADK Web UI for SearchJourneyAgent.",
    )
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

    # observability
    obs_parser = subparsers.add_parser(
        "observability",
        help="Manage or inspect the local Grafana, Prometheus, and Tempo observability stack.",
    )
    obs_parser.add_argument(
        "action",
        nargs="?",
        default="info",
        choices=["info", "up", "down", "status"],
        help="Observability action: info (default), up, down, or status.",
    )

    # doctor
    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Diagnose environment, configuration, and dependencies.",
    )
    doctor_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Display extended diagnostic information.",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for `ai-search-journey-lab`."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.info or args.command == "info":
        print_overview()
        return 0

    if args.command == "ui":
        return run_streamlit_ui(
            port=args.port,
            with_observability=not args.no_observability,
            headless=args.headless,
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

    # Default behavior when invoked with no subcommand: launch the local Streamlit experience
    return run_streamlit_ui(
        port=args.port,
        with_observability=not args.no_observability,
        headless=args.headless,
    )


if __name__ == "__main__":
    raise SystemExit(main())
