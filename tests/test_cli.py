"""Unit tests for the `ai-search-journey-lab` CLI entry point."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from ai_search_journey import __version__
from ai_search_journey.cli import (
    COMMANDS,
    DEFAULT_ADK_PORT,
    DEFAULT_STREAMLIT_PORT,
    _get_installed_agents_parent_dir,
    _get_installed_app_path,
    main,
)
from ai_search_journey.evaluation import build_offline_journey, load_fixture
from ai_search_journey.models import JourneyResult
from ai_search_journey.presets import DEMO_PRESETS


def test_cli_paths_resolve_inside_package() -> None:
    """Verify CLI resolves installed app.py and ADK parent directory cleanly."""
    app_path = _get_installed_app_path()
    assert app_path.is_file()
    assert app_path.name == "app.py"

    agents_parent = _get_installed_agents_parent_dir()
    assert (agents_parent / "ai_search_journey" / "adk" / "agent.py").is_file()


def test_cli_info_prints_all_local_urls(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify `ai-search-journey-lab info` prints Streamlit, Observability, and ADK Web URLs."""
    exit_code = main(["info"])
    assert exit_code == 0

    captured = capsys.readouterr().out
    assert f"AI Search Journey Lab v{__version__}" in captured
    assert f"http://localhost:{DEFAULT_STREAMLIT_PORT}" in captured
    assert "http://localhost:3000" in captured
    assert "http://localhost:9090" in captured
    assert "http://localhost:3000/explore" in captured
    assert f"http://127.0.0.1:{DEFAULT_ADK_PORT}" in captured


def test_cli_info_flag_prints_overview(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify `ai-search-journey-lab --info` prints overview without starting servers."""
    exit_code = main(["--info"])
    assert exit_code == 0
    assert "Local Streamlit App" in capsys.readouterr().out


def test_cli_ui_subcommand_invokes_streamlit() -> None:
    """Verify `ai-search-journey-lab ui` launches Streamlit with installed app.py."""
    with mock.patch("subprocess.call", return_value=0) as mock_call:
        exit_code = main(["ui", "--port", "8510", "--no-observability", "--headless"])
    assert exit_code == 0
    mock_call.assert_called_once()
    cmd = mock_call.call_args.args[0]
    assert "streamlit" in cmd
    assert "8510" in cmd
    assert "--server.headless" in cmd


def test_cli_adk_web_subcommand_invokes_adk() -> None:
    """Verify `ai-search-journey-lab adk-web` invokes `adk web` on configured host and port."""
    with (
        mock.patch("shutil.which", return_value="/usr/local/bin/adk"),
        mock.patch("subprocess.call", return_value=0) as mock_call,
    ):
        exit_code = main(["adk-web", "--host", "127.0.0.1", "--port", "8005"])
    assert exit_code == 0
    mock_call.assert_called_once()
    cmd = mock_call.call_args.args[0]
    assert cmd[0] == "/usr/local/bin/adk"
    assert cmd[1] == "web"
    assert "8005" in cmd


# --------------------------------------------------------------------------------------------
# First-class CLI commands: run, demo, version, help, errors
# --------------------------------------------------------------------------------------------

FIXTURE = Path(__file__).resolve().parent.parent / "evals" / "fixtures"


def _fake_journey() -> JourneyResult:
    return build_offline_journey(load_fixture(FIXTURE / "coffee_geekdom_group_evening.json"))


def test_cli_run_subcommand_invokes_streamlit() -> None:
    """`run` is the primary way to launch the app; `ui` stays as an alias."""
    with mock.patch("subprocess.call", return_value=0) as mock_call:
        exit_code = main(["run", "--port", "8511", "--no-observability", "--headless"])
    assert exit_code == 0
    cmd = mock_call.call_args.args[0]
    assert cmd[1:4] == ["-m", "streamlit", "run"]
    assert cmd[4].endswith("app.py")
    assert "8511" in cmd


def test_cli_version_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"ai-search-journey-lab {__version__}"
    assert "Python" in out


def test_cli_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"ai-search-journey-lab {__version__}"


def test_cli_root_help_lists_every_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "Usage:" in out and "Examples:" in out
    for name, _ in COMMANDS:
        assert name in out


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("run", "--port"),
        ("demo", "--question"),
        ("doctor", "--verbose"),
        ("eval", "--live"),
        ("observability", "status"),
        ("adk-web", "--host"),
        ("version", "usage:"),
    ],
)
def test_cli_subcommand_help(
    command: str, expected: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        main([command, "--help"])
    assert exc.value.code == 0
    assert expected in capsys.readouterr().out


def test_cli_invalid_command_suggests_closest(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["doctr"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "Unknown command 'doctr'" in err
    assert "Did you mean: ai-search-journey-lab doctor?" in err


def test_cli_invalid_option_returns_nonzero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["demo", "--no-such-flag"])
    assert exc.value.code == 2
    assert "Error:" in capsys.readouterr().err


def test_cli_demo_list_needs_no_keys(capsys: pytest.CaptureFixture[str]) -> None:
    with mock.patch("ai_search_journey.cli._missing_api_keys") as keys:
        assert main(["demo", "--list"]) == 0
    keys.assert_not_called()
    out = capsys.readouterr().out
    for key in DEMO_PRESETS:
        assert key in out


def test_cli_demo_without_keys_explains_fix(capsys: pytest.CaptureFixture[str]) -> None:
    with mock.patch(
        "ai_search_journey.cli._missing_api_keys", return_value=["GEMINI_API_KEY"]
    ), mock.patch("ai_search_journey.cli._run_journey") as run:
        assert main(["demo"]) == 1
    run.assert_not_called()
    err = capsys.readouterr().err
    assert "Missing GEMINI_API_KEY" in err
    assert "ai-search-journey-lab doctor" in err


def test_cli_demo_renders_journey_summary(capsys: pytest.CaptureFixture[str]) -> None:
    async def fake_run(question: str, on_step: object) -> JourneyResult:
        assert "Beacon" in question
        return _fake_journey()

    with mock.patch("ai_search_journey.cli._missing_api_keys", return_value=[]), mock.patch(
        "ai_search_journey.cli._run_journey", side_effect=fake_run
    ):
        assert main(["demo", "beacon-coffee"]) == 0
    out = capsys.readouterr().out
    assert "Top 3 of 4 candidates" in out
    assert "1. Halcyon Southtown" in out
    assert "Query fan-out (4 tasks)" in out
    assert "Answer" in out


def test_cli_demo_custom_question_and_json(capsys: pytest.CaptureFixture[str]) -> None:
    seen: list[str] = []

    async def fake_run(question: str, on_step: object) -> JourneyResult:
        seen.append(question)
        return _fake_journey()

    with mock.patch("ai_search_journey.cli._missing_api_keys", return_value=[]), mock.patch(
        "ai_search_journey.cli._run_journey", side_effect=fake_run
    ):
        assert main(["demo", "-q", "  late-night cafe near Times Square ", "--json"]) == 0
    assert seen == ["late-night cafe near Times Square"]
    captured = capsys.readouterr()
    payload = json.loads(captured.out)  # stdout is pure JSON; progress went to stderr
    assert payload["ranking"][0]["candidate"]["name"] == "Halcyon Southtown"
    assert "Running search journey" in captured.err


def test_cli_demo_api_failure_is_reported_cleanly(capsys: pytest.CaptureFixture[str]) -> None:
    async def failing_run(question: str, on_step: object) -> JourneyResult:
        raise RuntimeError("Gemini API request failed: 503 UNAVAILABLE. high demand")

    with mock.patch("ai_search_journey.cli._missing_api_keys", return_value=[]), mock.patch(
        "ai_search_journey.cli._run_journey", side_effect=failing_run
    ):
        assert main(["demo"]) == 1
    err = capsys.readouterr().err
    assert "503 UNAVAILABLE" in err
    assert "GEMINI_MODEL" in err  # actionable hint
    assert "Traceback" not in err


def test_cli_demo_rejects_unknown_preset(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["demo", "not-a-preset"])
    assert exc.value.code == 2


def test_cli_observability_status(capsys: pytest.CaptureFixture[str], tmp_path: Path,
                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "docker-compose.observability.yml").write_text("services: {}\n")
    with mock.patch("shutil.which", return_value="/usr/bin/docker"), mock.patch(
        "ai_search_journey.cli._check_endpoint", side_effect=[True, False, True]
    ):
        assert main(["observability", "status"]) == 0
    out = capsys.readouterr().out
    assert "Grafana" in out and "UP" in out
    assert "Prometheus" in out and "DOWN" in out


def test_cli_does_not_import_streamlit() -> None:
    code = (
        "import sys\n"
        "from ai_search_journey.cli import main\n"
        "assert main(['version']) == 0\n"
        "assert 'streamlit' not in sys.modules, 'CLI must not import Streamlit'\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)


def test_cli_entry_point_is_registered() -> None:
    """The console script installed by pip points at cli:main."""
    from importlib.metadata import entry_points

    scripts = {ep.name: ep.value for ep in entry_points(group="console_scripts")}
    assert scripts.get("ai-search-journey-lab") == "ai_search_journey.cli:main"


def test_short_error_drops_raw_api_payload() -> None:
    from ai_search_journey.cli import short_error

    raw = (
        "Gemini Google Search grounding request failed: 429 RESOURCE_EXHAUSTED. "
        "{'error': {'code': 429, 'message': 'You exceeded your current quota', "
        "'details': [{'@type': 'type.googleapis.com/google.rpc.Help'}]}}"
    )
    assert short_error(raw) == (
        "Gemini Google Search grounding request failed: 429 RESOURCE_EXHAUSTED"
    )
    assert short_error("plain message.") == "plain message"
    assert len(short_error("x" * 500)) == 160


def test_cli_demo_failed_step_shows_short_error_once(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from ai_search_journey.models import (
        JourneyExecutionTrace,
        JourneyStepTiming,
        StepExecutionStatus,
    )

    raw = "Grounding request failed: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429}}"

    async def failing_run(question: str, on_step: Any) -> JourneyResult:
        on_step(
            JourneyStepTiming(
                key="search", label="Grounding", status=StepExecutionStatus.FAILED,
                duration_seconds=2.0, error=raw,
            ),
            JourneyExecutionTrace(),
        )
        raise RuntimeError(raw)

    with mock.patch("ai_search_journey.cli._missing_api_keys", return_value=[]), mock.patch(
        "ai_search_journey.cli._run_journey", side_effect=failing_run
    ):
        assert main(["demo"]) == 1
    captured = capsys.readouterr()
    assert "{'error'" not in captured.out + captured.err
    assert "429 RESOURCE_EXHAUSTED" in captured.out
    assert "quota" in captured.err  # actionable hint still derived from the full error
