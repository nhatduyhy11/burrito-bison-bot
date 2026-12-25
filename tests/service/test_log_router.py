import asyncio
import io
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from hauntedroom.service.log_router import SessionLog, _RoutedStream


class LogRouterTest(IsolatedAsyncioTestCase):
    async def test_parallel_sessions_keep_separate_logs_and_the_console(self):
        console = io.StringIO()
        logs = {"a": [], "b": []}

        async def child(name):
            await asyncio.sleep(0)
            print(f"{name} child")

        async def session(name):
            SessionLog(logs[name].append).activate()
            print(f"\x1b[92m{name} start\x1b[0m")
            await asyncio.create_task(child(name))

        with patch("sys.stdout", _RoutedStream(console)):
            await asyncio.gather(
                asyncio.create_task(session("a")), asyncio.create_task(session("b"))
            )
            print("outside")
        self.assertEqual(logs["a"], ["a start", "a child"])
        self.assertEqual(logs["b"], ["b start", "b child"])
        self.assertIn("outside", console.getvalue())
        self.assertIn("a child", console.getvalue())

    def test_joins_partial_writes_and_keeps_redrawn_text(self):
        lines = []
        log = SessionLog(lines.append)
        for text in ("wait 2s", "\rwait 1s", "\r\n", "\n", "do", "ne\n"):
            log.write(text)
        self.assertEqual(lines, ["wait 1s", "done"])

    def test_works_without_console_and_with_a_limited_one(self):
        self.assertEqual(_RoutedStream(None).write("xin chào"), 8)
        raw = io.BytesIO()
        stream = _RoutedStream(io.TextIOWrapper(raw, encoding="ascii"))
        stream.write("chào\n")
        stream.flush()
        self.assertEqual(raw.getvalue().strip(), b"ch?o")
