"""Send each session's ``print()`` output to its own log, and still to the console.

Flows report progress with ``print()``. A context variable names the session that
is printing: every asyncio task inherits it, so parallel accounts never mix logs.
"""
from __future__ import annotations

import re
import sys
import threading
from collections.abc import Callable
from contextvars import ContextVar
from typing import TextIO

LineSink = Callable[[str], None]
ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

_current: ContextVar[SessionLog | None] = ContextVar("session_log", default=None)


class SessionLog:
    """Split written text into clean lines for one session."""

    def __init__(self, sink: LineSink) -> None:
        self._sink = sink
        self._pending = ""
        self._lock = threading.Lock()

    def write(self, text: str) -> None:
        with self._lock:
            *lines, self._pending = (self._pending + text).split("\n")
        for line in lines:
            # "\r" redraws a line in the terminal: keep what stays visible.
            line = ANSI_PATTERN.sub("", line).rstrip("\r").rsplit("\r", 1)[-1]
            if line.strip():
                self._sink(line)

    def activate(self) -> None:
        """Route prints of the current context (and tasks it starts) here."""
        _current.set(self)


class _RoutedStream:
    """Stand-in for ``sys.stdout``; unknown attributes go to the real stream."""

    def __init__(self, console: TextIO | None) -> None:
        self._console = console

    def write(self, text: str) -> int:
        log = _current.get()
        if log is not None:
            log.write(text)
        # pythonw has no console, and an old one may lack Vietnamese letters.
        if self._console is not None:
            try:
                self._console.write(text)
            except UnicodeEncodeError:
                encoding = self._console.encoding or "ascii"
                self._console.write(text.encode(encoding, "replace").decode(encoding))
        return len(text)

    def flush(self) -> None:
        if self._console is not None:
            self._console.flush()

    def isatty(self) -> bool:
        return self._console is not None and self._console.isatty()

    def __getattr__(self, name: str) -> object:
        return getattr(self._console, name)


def install_log_router() -> None:
    if not isinstance(sys.stdout, _RoutedStream):
        sys.stdout = _RoutedStream(sys.stdout)  # type: ignore[assignment]
