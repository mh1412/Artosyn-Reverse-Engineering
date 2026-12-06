"""Freeze qualified training calibration before examining a separate recording."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
import numpy as np
import research_decoder as d
from artifact_io import DEFAULT_TABLE, ROOT, sha, table_bytes

IMPLEMENTATION = ('artifact_io.py', 'research_decoder.py', 'supplied_receiver.py',
                  'scan_capture.py', 'decode_scan.py', 'decode_frozen.py',
                  'freeze_calibration.py')


def create(calibration, out, tables=DEFAULT_TABLE, profile='MCS8'):
    calibration, out, tables = map(Path, (calibration, out, tables))
    report_path = calibration / 'RESULTS.json'
    report = json.loads(report_path.read_text())
    cal = report['calibrations'][profile]
    if cal.get('calibration_pass') is not True:
        raise ValueError('prior calibration did not pass')
    digest = hashlib.sha256(table_bytes(tables)).hexdigest()
    if report['tables_sha256'] != digest or cal['tables_sha256'] != digest:
        raise ValueError('calibration/table identity mismatch')
    flips_path = calibration / f'{profile}-physical-sign-flips.npy'
    d.bits(np.load(flips_path, allow_pickle=False), (2, 18432))
    out.mkdir(parents=True, exist_ok=False)
    name = 'tables.json.gz' if tables.suffix == '.gz' else 'tables.json'
    for source, target in [(tables, name), (report_path, 'calibration-results.json'),
                           (flips_path, 'physical-sign-flips.npy')]:
        shutil.copyfile(source, out / target)
    manifest = dict(schema='ar8030-calibration-freeze-v1', profile=profile,
                    tables=name, calibration_results='calibration-results.json',
                    flips='physical-sign-flips.npy',
                    files={n: sha(out / n) for n in
                           (name, 'calibration-results.json', 'physical-sign-flips.npy')},
                    implementation={n: sha(ROOT / n) for n in IMPLEMENTATION},
                    scope='Training calibration only. Do not refit on test recordings.')
    (out / 'freeze.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--calibration', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--tables', type=Path, default=DEFAULT_TABLE)
    parser.add_argument('--profile', choices=['MCS8', 'MCS10'], default='MCS8')
    a = parser.parse_args()
    create(a.calibration, a.out, a.tables, a.profile)
    print('Frozen calibration written. Preserve it before scanning the test recording.')


if __name__ == '__main__':
    main()
