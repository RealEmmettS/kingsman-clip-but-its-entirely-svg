#!/usr/bin/env python3
"""Negative controls for the independent XML and compressed-picture tests."""
import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from audit_svg import audit
import compare_packets


class Drawings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svg = (ROOT/'media/Comparisons/09100.svg').read_bytes()

    def test_doorway_matches(self):
        self.assertEqual(audit(self.svg,9100)[:2],(41,9867))
        self.assertEqual(hashlib.sha256(self.svg).hexdigest(),
                         'e731c073a1645a7afee8e8e9bcd11cd42dd98944f498a9ce771105b8b6d09dbb')

    def test_titles_are_excluded_from_artwork_hash(self):
        renamed=self.svg.replace(b'Free Bird / 09100',b'Free Bird / 09101')
        self.assertEqual(audit(self.svg,9100),audit(renamed,9101))

    def test_rejects_extra_layers_resources_and_events(self):
        for extra in [b'<image href="data:image/png;base64,AA=="/>',b'<video/>',b'<use href="#a"/>',
                      b'<foreignObject/>',b'<script/>',b'<style/>',b'<filter/>',b'<a/>',b'<g/>',
                      b'<metadata/>',b'<rect/>',b'<path id="tone-test" fill="url(#a)" d="M1 2Z"/>']:
            with self.subTest(extra=extra):
                with self.assertRaises((ValueError,ET.ParseError)):
                    audit(self.svg.replace(b'</svg>',extra+b'</svg>'),9100)
        for old,new in [(b'<path ',b'<path onload="f()" '),(b'<svg ',b'<svg style="display:none" '),
                        (b'<svg ',b'<!DOCTYPE svg><svg '),(b'<rect ',b'<rect filter="url(#f)" '),
                        (b' d="M',b' d="q'),(b'Z"',b'"'),(b'<svg ',b'<?xml-stylesheet href="a"?><svg ')]:
            with self.subTest(new=new):
                with self.assertRaises((ValueError,ET.ParseError)):
                    audit(self.svg.replace(old,new,1),9100)


class Pictures(unittest.TestCase):
    def test_container_offsets_do_not_mask_sample_differences(self):
        # Mock FFprobe offsets only. The comparison reads and compares actual file bytes.
        with tempfile.TemporaryDirectory() as folder:
            a,b = Path(folder)/'a.mp4',Path(folder)/'b.mp4'
            a.write_bytes(b'RELEASE.'+b'123456')
            b.write_bytes(b'REDRAW.'+b'123456')
            cfg={'codec_name':'h264','extradata_hash':'same'}
            first=[dict(pos=8,size=3,pts=1001,dts=0,duration=1001,flags='K'),
                   dict(pos=11,size=3,pts=0,dts=1001,duration=1001,flags='_')]
            second=copy.deepcopy(first)
            for p in second:p['pos']-=1
            def run():
                with patch.object(compare_packets,'probe',side_effect=[(cfg,first),(cfg,second)]):
                    return compare_packets.compare(a,b)
            result, rows=run()
            self.assertEqual(result['byte_identical_pictures'],2)
            self.assertNotEqual(result['release_mp4_sha256'],result['silent_rebuild_mp4_sha256'])
            self.assertEqual([row['decode_order'] for row in rows],[1,0])
            b.write_bytes(b'REDRAW.'+b'1234X6')
            second[0]['dts']=77
            result, rows=run()
            self.assertEqual(result['byte_identical_pictures'],1)
            self.assertEqual(result['same_timing_and_flags'],1)
            self.assertEqual(rows[0]['bytes_equal'],0)
            self.assertEqual(rows[1]['timing_and_flags_equal'],0)
            self.assertNotEqual(result['release_video_sha256'],result['rebuilt_video_sha256'])


if __name__=='__main__':
    unittest.main()
