"""Terminal styling for the CLI: colors, rounded boxes, and status lines.

Dependency-free. Colors are used only when the output is an interactive terminal (or
``FORCE_COLOR`` is set) and are disabled by ``NO_COLOR``. Unicode glyphs fall back to ASCII
when the output encoding cannot represent them, so piped and redirected output stays clean.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from dataclasses import dataclass
from typing import Iterable, TextIO

ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*m")

# Warm accent color (truecolor RGB and nearest 256-color index).
ACCENT_RGB = (215, 119, 87)
ACCENT_256 = 173


@dataclass(frozen=True)
class Glyphs:
    """Characters used for boxes, bullets, and status markers."""

    top_left: str
    top_right: str
    bottom_left: str
    bottom_right: str
    horizontal: str
    vertical: str
    mark: str
    bullet: str
    branch: str
    ok: str
    warn: str
    fail: str
    unknown: str
    prompt: str
    sep: str


UNICODE_GLYPHS = Glyphs("╭", "╮", "╰", "╯", "─", "│", "✦", "●", "⎿", "✓", "!", "✗", "?", ">", "·")
ASCII_GLYPHS = Glyphs("+", "+", "+", "+", "-", "|", "*", "*", "`-", "+", "!", "x", "?", ">", "-")


# Readable ASCII stand-ins for typographic characters used in CLI text.
_ASCII_FALLBACKS = str.maketrans(
    {"–": "-", "—": "-", "·": "-", "★": "*", "→": "->", "…": "...", "\u2011": "-"}
)


def visible_len(text: str) -> int:
    """Length of text as displayed, ignoring ANSI color codes."""
    return len(ANSI_PATTERN.sub("", text))


def shorten_middle(text: str, max_len: int) -> str:
    """Shorten long text (e.g. paths) by replacing the middle with an ellipsis."""
    if max_len < 5 or len(text) <= max_len:
        return text
    keep = max_len - 3
    return f"{text[: keep // 2]}...{text[-(keep - keep // 2):]}"


def _enable_windows_ansi() -> bool:
    """Turn on ANSI escape processing in the Windows console. Returns False on failure."""
    # sys.platform (not os.name) so mypy skips this Windows-only code when checking other OSes.
    if sys.platform != "win32":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        enable_virtual_terminal_processing = 0x0004
        new_mode = mode.value | enable_virtual_terminal_processing
        return bool(kernel32.SetConsoleMode(handle, new_mode))
    except Exception:
        return False


def _detect_color(stream: TextIO) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    if os.environ.get("TERM") == "dumb":
        return False
    is_tty = bool(getattr(stream, "isatty", lambda: False)())
    return is_tty and _enable_windows_ansi()


def _detect_truecolor() -> bool:
    return (
        os.environ.get("COLORTERM", "").lower() in {"truecolor", "24bit"}
        or "WT_SESSION" in os.environ  # Windows Terminal
        or os.environ.get("TERM_PROGRAM") in {"vscode", "iTerm.app", "WezTerm"}
    )


def _detect_unicode(stream: TextIO) -> bool:
    encoding = getattr(stream, "encoding", None) or "ascii"
    try:
        "".join(
            [UNICODE_GLYPHS.top_left, UNICODE_GLYPHS.mark, UNICODE_GLYPHS.branch, "★"]
        ).encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


class Terminal:
    """Styled writer bound to one output stream (stdout by default)."""

    def __init__(
        self,
        stream: TextIO | None = None,
        *,
        color: bool | None = None,
        unicode: bool | None = None,
        width: int | None = None,
    ) -> None:
        self.stream = stream if stream is not None else sys.stdout
        self.color = _detect_color(self.stream) if color is None else color
        self.truecolor = self.color and _detect_truecolor()
        use_unicode = _detect_unicode(self.stream) if unicode is None else unicode
        self.glyphs = UNICODE_GLYPHS if use_unicode else ASCII_GLYPHS
        self.width = width or shutil.get_terminal_size((100, 24)).columns

    # --- Inline styles -------------------------------------------------------------------

    def _sgr(self, text: str, code: str) -> str:
        return f"\x1b[{code}m{text}\x1b[0m" if self.color else text

    def accent(self, text: str) -> str:
        """Brand accent color."""
        if self.truecolor:
            r, g, b = ACCENT_RGB
            return self._sgr(text, f"38;2;{r};{g};{b}")
        return self._sgr(text, f"38;5;{ACCENT_256}")

    def bold(self, text: str) -> str:
        return self._sgr(text, "1")

    def dim(self, text: str) -> str:
        return self._sgr(text, "2")

    def green(self, text: str) -> str:
        return self._sgr(text, "32")

    def yellow(self, text: str) -> str:
        return self._sgr(text, "33")

    def red(self, text: str) -> str:
        return self._sgr(text, "31")

    def code(self, text: str) -> str:
        """A command the user can type."""
        return self.bold(text)

    # --- Status markers ------------------------------------------------------------------

    def ok(self) -> str:
        return self.green(self.glyphs.ok)

    def warn(self) -> str:
        return self.yellow(self.glyphs.warn)

    def fail(self) -> str:
        return self.red(self.glyphs.fail)

    def unknown(self) -> str:
        return self.dim(self.glyphs.unknown)

    # --- Block output --------------------------------------------------------------------

    def line(self, text: str = "") -> None:
        if self.glyphs is ASCII_GLYPHS:
            text = text.translate(_ASCII_FALLBACKS)
        try:
            print(text, file=self.stream)
        except UnicodeEncodeError:
            encoding = getattr(self.stream, "encoding", None) or "ascii"
            print(text.encode(encoding, errors="replace").decode(encoding), file=self.stream)

    def box(self, lines: Iterable[str], *, padding: int = 1) -> None:
        """Print lines inside a rounded box sized to its widest line."""
        rows = list(lines)
        g = self.glyphs
        inner = max((visible_len(r) for r in rows), default=0) + 2 * padding
        border = self.dim
        self.line(border(g.top_left + g.horizontal * inner + g.top_right))
        for row in rows:
            fill = " " * (inner - 2 * padding - visible_len(row))
            pad = " " * padding
            self.line(f"{border(g.vertical)}{pad}{row}{fill}{pad}{border(g.vertical)}")
        self.line(border(g.bottom_left + g.horizontal * inner + g.bottom_right))

    def heading(self, text: str) -> None:
        """A section heading: accent bullet + bold text."""
        self.line(f"{self.accent(self.glyphs.bullet)} {self.bold(text)}")

    def branch(self, lines: Iterable[str]) -> None:
        """Indented result lines under a heading; the first line gets the branch glyph."""
        prefix = f"  {self.dim(self.glyphs.branch)}  "
        indent = " " * (visible_len(prefix))
        for i, text in enumerate(lines):
            self.line(f"{prefix if i == 0 else indent}{text}")

    def kv(
        self, rows: Iterable[tuple[str, str]], *, indent: int = 5, branch: bool = False
    ) -> None:
        """Aligned key/value rows; with ``branch=True`` the first row gets the branch glyph."""
        items = list(rows)
        width = max((visible_len(k) for k, _ in items), default=0)
        for i, (key, value) in enumerate(items):
            gap = " " * (width - visible_len(key) + 2)
            lead = f"  {self.dim(self.glyphs.branch)}  " if branch and i == 0 else " " * indent
            self.line(f"{lead}{self.dim(key)}{gap}{value}")

    def error(self, message: str, hint: str | None = None) -> None:
        """An error line, with an optional hint underneath."""
        self.line(f"{self.fail()} {self.bold('Error:')} {message}")
        if hint:
            self.branch([self.dim(hint)])

    def warning(self, message: str) -> None:
        self.line(f"{self.warn()} {message}")

    def success(self, message: str) -> None:
        self.line(f"{self.ok()} {message}")
