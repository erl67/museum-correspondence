"""Render a temporary reader over the local public indexes. No publisher login or HTTP server."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
WEBSITE = PROJECT.parent / 'ericlaslo-website'
SITE = PROJECT / 'local/cmu-diplodocus-douglass/batch-site'
sys.path[:0] = [str(PROJECT), str(WEBSITE)]
sys.dont_write_bytecode = True

import reader_files
from scripts.cmu_collections import COLLECTIONS
from scripts.cmu_layout import stage, check_staged
from scripts.cmu_publication import build
from scripts.cmu_data import node_executable


def main():
    manifest = json.loads((SITE / 'correspondence/manifest.json').read_bytes())
    with TemporaryDirectory(dir=PROJECT / 'local', prefix='browser-') as folder:
        preview = Path(folder)
        hashes = stage(reader_files, preview, WEBSITE / 'dist', PROJECT / 'website/correspondence',
                       manifest['collections'], ())
        check_staged(preview, hashes)
        # Exercise a real new collection key absent from the website script's original list.
        with patch.dict(COLLECTIONS, future=dict(label='Future collection')):
            letters = []
            for n, key in enumerate(('future', 'douglass'), 1):
                source = dict(collection_key=key, url=f'https://example.test/{n}', title='A to B',
                              genre='letters', date='1901', series='', holding='', item_id=str(n))
                letters.append(dict(letter_id=f'ltr_{n:032x}', archive_source=source, summary='Public letter',
                                    scans=[], pages=[dict(text='A public letter.', annotations=[])]))
            build(preview / 'future', {'letters': letters}, [], [])
        env = os.environ.copy()
        bundled = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules'
        if (bundled / 'playwright').is_dir():
            env.setdefault('NODE_PATH', str(bundled))
        subprocess.run([node_executable(), str(PROJECT / 'test/cmu_browser.cjs'), str(preview), str(SITE),
                        str(WEBSITE / 'dist')], check=True, cwd=PROJECT, env=env)
        check_staged(preview, hashes)


if __name__ == '__main__':
    main()
