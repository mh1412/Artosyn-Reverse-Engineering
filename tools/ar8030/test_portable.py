"""Input/freeze regressions using explicitly synthetic qualification metadata."""
import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
import numpy as np
from artifact_io import DEFAULT_TABLE, table_bytes, load_capture
from freeze_calibration import create
from decode_frozen import load_frozen


class PortableTests(unittest.TestCase):
    def test_capture_shape_and_metadata_rejections(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / 'iq.npy'
            meta = dict(sample_rate=32000000, complete=True,
                        settings=[dict(bandwidth=24000000)])
            def check(data, metadata):
                np.save(p, data)
                p.with_suffix('.json').write_text(json.dumps(metadata))
                return load_capture(p)
            good = np.zeros(100000, np.complex64)
            self.assertEqual(check(good, meta)[0].shape, good.shape)
            self.assertEqual(check(good[None, :], meta)[0].shape, good.shape)
            for key, value in [('sample_rate', 8000000), ('complete', 'true'),
                               ('complete', False), ('overflows', 1), ('discontinuities', 1),
                               ('settings', [dict(bandwidth=6000000)])]:
                bad = {**meta, key: value}
                with self.assertRaises(ValueError): check(good, bad)
            for bad in [np.zeros((2, 100000), np.complex64), good.real, good[:10],
                        np.full(100000, np.nan, np.complex64)]:
                with self.assertRaises(ValueError): check(bad, meta)

    def test_portable_freeze_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); cal = root / 'training'; cal.mkdir()
            digest = hashlib.sha256(table_bytes(DEFAULT_TABLE)).hexdigest()
            report = dict(tables_sha256=digest, calibrations=dict(MCS8=dict(
                calibration_pass=True, tables_sha256=digest)), synthetic_test_only=True)
            (cal / 'RESULTS.json').write_text(json.dumps(report))
            np.save(cal / 'MCS8-physical-sign-flips.npy', np.zeros((2, 18432), np.uint8))
            create(cal, root / 'frozen')
            shutil.move(root / 'frozen', root / 'relocated with spaces')
            p = root / 'relocated with spaces' / 'freeze.json'
            receiver, profile = load_frozen(p)
            self.assertEqual(profile, 'MCS8');self.assertTrue(receiver.qualified)
            original = json.loads(p.read_text())
            for mutation in ('missing_implementation', 'wrong_implementation', 'outside_path', 'missing_digest'):
                obj = copy.deepcopy(original)
                if mutation == 'missing_implementation':obj['implementation'].pop('research_decoder.py')
                elif mutation == 'wrong_implementation':obj['implementation']['research_decoder.py'] = '0'*64
                elif mutation == 'outside_path':obj['flips'] = '../physical-sign-flips.npy'
                else:obj['files'].pop(obj['flips'])
                p.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):load_frozen(p)
            p.write_text(json.dumps(original))
            f = p.parent / original['flips'];f.write_bytes(f.read_bytes() + b'changed')
            with self.assertRaises(ValueError):load_frozen(p)
            report['calibrations']['MCS8']['calibration_pass'] = False
            (cal / 'RESULTS.json').write_text(json.dumps(report))
            with self.assertRaises(ValueError):create(cal, root / 'must-not-exist')
            self.assertFalse((root / 'must-not-exist').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
