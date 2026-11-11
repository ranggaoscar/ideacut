"""An export must not attach stale narration to intervening user edits."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests._pkg import Context, load


class ExportRevisionTests(unittest.TestCase):
    def test_matching_revision_saves_timings_and_audio_then_survives_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            load(Path(directory))
            from ideacut.store import Store
            db = Store(directory)
            project, _ = db.create({'title': 'Stable export', 'scenes': [
                {'type': 'title', 'headline': 'Saved', 'duration': 3}]})
            clips = {'s1': {'file': 'voice.wav', 'seconds': 5, 'hash': 'ok'}}
            saved = db.remember_audio(project['id'], clips, expected_revision=1, ops=[
                {'op': 'update', 'scene': 1, 'fields': {'duration': 6}}])
            reopened = Store(directory).get(project['id'])
            self.assertEqual(reopened, saved)
            self.assertEqual(reopened['revision'], 2)
            self.assertEqual(reopened['scenes'][0]['duration'], 6)
            self.assertEqual(reopened['narration_audio'], clips)

    def test_intervening_edit_aborts_before_stale_audio_is_saved(self):
        with tempfile.TemporaryDirectory() as directory:
            plugin = load(Path(directory))
            ctx = Context()
            plugin.register(ctx)
            from ideacut import sound, render
            from ideacut.store import Store
            db = Store(directory)
            project, _ = db.create({'title': 'Export race', 'voice': True, 'music': 'none', 'scenes': [
                {'type': 'title', 'headline': 'Before', 'narration': 'Original sentence.', 'duration': 3}]})

            def narrate(snapshot, *_args):
                db.edit(project['id'], [{'op': 'update', 'scene': 1, 'fields': {
                    'headline': 'User edit', 'narration': 'New sentence.'}}])
                return {'s1': {'file': 'stale.wav', 'seconds': 20, 'hash': 'old'}}

            with patch.object(sound, 'narrate', narrate), patch.object(render, 'export') as export:
                result = json.loads(ctx.tools['ideacut_export']['handler']({'project_id': project['id']}))
            saved = db.get(project['id'])
            self.assertIn('changed', result.get('error', '').lower())
            self.assertEqual(saved['scenes'][0]['headline'], 'User edit')
            self.assertEqual(saved['scenes'][0]['narration'], 'New sentence.')
            self.assertEqual(saved['scenes'][0]['duration'], 3)
            self.assertNotIn('narration_audio', saved)
            export.assert_not_called()
