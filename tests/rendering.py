#!/usr/bin/env python3
"""Check the strict drawing reader, raw pixel digest and presentation order on macOS."""
import csv
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT/'build/svg_worker'
RENDER = ROOT/'build/render_svg'
FRAMES = ROOT/'media/Free Bird - SVG/Frames'
SHAPE = ('<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="1608" viewBox="0 0 6144 2576" '
         'preserveAspectRatio="none" fill-rule="evenodd"><title>Free Bird / 00000</title>'
         '<rect width="6144" height="2576" fill="#07090e"/>'
         '<path id="tone-019" fill="#e8b560" d="M0 0l3072 0 0 2576-3072 0 0-2576Z"/></svg>')


class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not WORKER.exists() or not RENDER.exists():
            subprocess.run(['bash', ROOT/'render/build.sh'], check=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def render(self, svg):
        (self.folder/'00000.svg').write_text(svg)
        report = self.folder/'audit.csv'
        run = subprocess.run([WORKER, self.folder, '1', '0', '1', '1', report, '--portrait'],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return run, report

    def test_output_is_the_hashed_surface(self):
        run, report = self.render(SHAPE)
        self.assertEqual(run.returncode, 0, run.stderr)
        with report.open() as f:
            record, = csv.DictReader(f)
        self.assertEqual(len(run.stdout), 2160*904*4)
        self.assertEqual(run.stdout[:4], bytes.fromhex('60b5e8ff'))
        self.assertEqual(run.stdout[-4:], bytes.fromhex('0e0907ff'))
        self.assertEqual(record['sha256'], hashlib.sha256(SHAPE.encode()).hexdigest())
        self.assertEqual(record['bgra_sha256'], hashlib.sha256(run.stdout).hexdigest())

    def test_unsupported_input_emits_no_picture(self):
        for text in [
            SHAPE.replace('<path', '<image href="data:image/png;base64,iVBORw0KGgo="/><path'),
            SHAPE.replace('<path', '<foreignObject/><path'),
            SHAPE.replace('<path', '<script/><path'),
            SHAPE.replace('<path', '<use href="#other"/><path'),
            SHAPE.replace('<path', '<path transform="translate(1 0)"'),
            SHAPE.replace('0-2576Z', '0-2575Z'),
            SHAPE.replace('0-2576Z', '0-2576'),
            SHAPE.replace('00000', '00001'),
            SHAPE.replace('3840', '1920'),
            SHAPE.replace('M0 0', 'M0 0\0'),
            SHAPE+'</svg>',
        ]:
            with self.subTest(text=text[-115:]):
                run, report = self.render(text)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(b'Frame 00000 failed', run.stderr)
                self.assertEqual(run.stdout, b'')
                with report.open() as f:
                    self.assertEqual(list(csv.DictReader(f)), [])

    @unittest.skipUnless((FRAMES/'02798.svg').exists(), 'Restore the SVG frames for the production regression test')
    def test_isolated_workers_match_a_single_worker(self):
        # Interleave dense drawings and soft shadow gradients at the same size.
        for i, index in enumerate([2798, 4504, 9100, 461, 6297, 2798, 4504, 9100]):
            src = (FRAMES/f'{index:05d}.svg').read_text()
            title = src.replace(f'Free Bird / {index:05d}', f'Free Bird / {i:05d}')
            (self.folder/f'{i:05d}.svg').write_text(title)
        tables = []
        for lanes in (1, 4):
            dest = self.folder/f'table-{lanes}.csv'
            subprocess.run([RENDER, self.folder, '1', '0', '8', str(lanes), dest],
                           stdout=subprocess.DEVNULL, check=True)
            with dest.open() as f:
                tables.append(list(csv.DictReader(f)))
        self.assertEqual([int(x['frame']) for x in tables[0]], list(range(8)))
        self.assertEqual(tables[0], tables[1])
        for i in range(3):
            self.assertEqual(tables[0][i]['bgra_sha256'], tables[0][i+5]['bgra_sha256'])


if __name__ == '__main__':
    unittest.main()
