"""Unit tests for the `ai-search-journey-lab` CLI entry point."""

from __future__ import annotations

from unittest import mock

import pytest

from ai_search_journey import __version__
from ai_search_journey.cli import (
    DEFAULT_ADK_PORT,
    DEFAULT_STREAMLIT_PORT,
    _get_installed_agents_parent_dir,
    _get_installed_app_path,
    main,
)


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
