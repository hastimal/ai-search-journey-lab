"""Tests for the dependency-free CLI terminal styling helpers."""

from __future__ import annotations

import io

import pytest

from ai_search_journey.cli_style import (
    ANSI_PATTERN,
    ASCII_GLYPHS,
    UNICODE_GLYPHS,
    Terminal,
    shorten_middle,
    visible_len,
)


def _utf8_buffer() -> io.TextIOWrapper:
    return io.TextIOWrapper(io.BytesIO(), encoding="utf-8")


def _read(stream: io.TextIOWrapper) -> str:
    stream.flush()
    stream.seek(0)
    return stream.read()


def test_plain_output_when_not_a_terminal() -> None:
    stream = _utf8_buffer()
    term = Terminal(stream)  # BytesIO-backed stream is not a TTY
    assert term.color is False
    term.heading("Hello")
    assert "\x1b[" not in _read(stream)


def test_force_color_and_no_color(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.delenv("NO_COLOR", raising=False)
    assert Terminal(_utf8_buffer()).color is True
    monkeypatch.setenv("NO_COLOR", "1")
    assert Terminal(_utf8_buffer()).color is False


def test_styles_wrap_text_in_ansi_codes_only_with_color() -> None:
    colored = Terminal(_utf8_buffer(), color=True)
    plain = Terminal(_utf8_buffer(), color=False)
    assert colored.bold("x") == "\x1b[1mx\x1b[0m"
    assert "\x1b[" in colored.accent("x")
    assert plain.accent("x") == "x"
    assert visible_len(colored.accent("abc")) == 3


def test_box_lines_have_equal_width_even_with_color() -> None:
    stream = _utf8_buffer()
    term = Terminal(stream, color=True, unicode=True)
    term.box([term.bold("short"), "a much longer line of text", ""])
    lines = _read(stream).splitlines()
    plain = [ANSI_PATTERN.sub("", line) for line in lines]
    assert plain[0].startswith(UNICODE_GLYPHS.top_left)
    assert plain[-1].startswith(UNICODE_GLYPHS.bottom_left)
    assert len({visible_len(line) for line in lines}) == 1


def test_ascii_fallback_for_non_unicode_streams() -> None:
    stream = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
    term = Terminal(stream, color=False)
    assert term.glyphs is ASCII_GLYPHS
    term.heading("V1–V5 · 4.5★ → done")  # typographic characters must not crash
    term.box(["boxed"])
    out = _read(stream)
    assert "* V1-V5 - 4.5* -> done" in out
    assert out.splitlines()[1].startswith("+")


def test_branch_and_kv_alignment() -> None:
    stream = _utf8_buffer()
    term = Terminal(stream, color=False, unicode=True)
    term.branch(["first", "second"])
    term.kv([("a", "1"), ("longer", "2")], branch=True)
    lines = _read(stream).splitlines()
    assert lines[0] == f"  {UNICODE_GLYPHS.branch}  first"
    assert lines[1] == "     second"
    assert lines[2].endswith("a       1")
    assert lines[3] == "     longer  2"


def test_error_includes_hint() -> None:
    stream = _utf8_buffer()
    Terminal(stream, color=False, unicode=True).error("Boom.", hint="Try again.")
    out = _read(stream)
    assert "Error: Boom." in out
    assert "Try again." in out


def test_shorten_middle() -> None:
    assert shorten_middle("short", 20) == "short"
    shortened = shorten_middle("C:/very/long/path/to/some/project/folder", 20)
    assert len(shortened) == 20
    assert shortened.startswith("C:/very") and shortened.endswith("folder")
