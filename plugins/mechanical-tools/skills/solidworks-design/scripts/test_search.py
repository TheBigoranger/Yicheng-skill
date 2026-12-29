"""Offline checks for the on-demand model cache and optional private notes."""
from io import BytesIO
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import search


class AtlasTests(unittest.TestCase):
    def test_archive_selection_and_integrity(self):
        buf = BytesIO()
        with ZipFile(buf,'w') as z:
            z.writestr('snapshot/sub/ok.step',b'known')
            z.writestr('snapshot/../unrelated',b'ignored')
        name = 'sub/ok.step'
        pack = {'url':'https://codeload.github.com/owner/project/zip/'+'a'*40,
                'files':{name:hashlib.sha256(b'known').hexdigest()}}
        with TemporaryDirectory() as tmp, patch.object(search,'cache_root',return_value=Path(tmp)), \
                patch.object(search,'download',return_value=buf.getvalue()) as get:
            folder,hit = search.materialize('test',pack,[name])
            self.assertFalse(hit)
            self.assertEqual([p for p in Path(tmp).rglob('*') if p.is_file()],[folder/name])
            self.assertTrue(search.materialize('test',pack,[name])[1])
            (folder/name).write_bytes(b'changed')
            with self.assertRaises(ValueError):
                search.materialize('test',pack,[name])
            get.assert_called_once()
        for value in ('../outside','/abc','D:/test','a\\b','a/../test','x:stream'):
            self.assertFalse(search.relative_file(value))
        with self.assertRaises(ValueError):
            search.download('https://codeload.github.com/org/name/zip/main',archive=True)
        with self.assertRaises(ValueError):
            search.fetch_card(search.BUNDLED/'atlas','draw',True)

    def test_notes_stay_external(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            note = base/'demo/rev-1/note.md'
            note.parent.mkdir(parents=True)
            note.write_text('# privatefixture',encoding='utf-8')
            note.with_name('preview.png').write_bytes(b'image')
            args = (search.BUNDLED,'privatefixture',1,base)
            row, = search.lookup(*args)
            self.assertEqual(row['notes'],[str(note.resolve())])
            self.assertTrue(row['image'])
            self.assertFalse(list(search.lookup(*args,include_notes=False)))
