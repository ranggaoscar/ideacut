"""Real Hermes dispatch may call sync plugin handlers on an asyncio thread."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tests._pkg import Context, load


class AsyncDispatchTests(unittest.TestCase):
    def test_capture_runs_outside_callers_event_loop(self):
        with tempfile.TemporaryDirectory() as folder:
            plugin = load(Path(folder))
            ctx = Context()
            plugin.register(ctx)
            from ideacut import render

            def capture(*args, **kwargs):
                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    return {'isolated': True}
                raise RuntimeError('Playwright cannot run inside an asyncio loop')

            async def dispatch():
                return json.loads(ctx.tools['ideacut_capture']['handler']({'url': 'https://example.com'}))

            with patch.object(render, 'capture', capture):
                result = asyncio.run(dispatch())
            self.assertEqual(result, {'isolated': True})
