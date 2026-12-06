"""Decode a separate recording using portable, hash-bound calibration; no refit."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import research_decoder as d
from artifact_io import ROOT, sha, table_bytes
from supplied_receiver import SuppliedReceiver
from decode_scan import VideoLedger


def load_frozen(path):
    path = Path(path)
    freeze = json.loads(path.read_text())
    if freeze.get('schema') != 'ar8030-calibration-freeze-v1':
        raise ValueError('unsupported freeze schema')
    from freeze_calibration import IMPLEMENTATION
    if set(freeze['implementation']) != set(IMPLEMENTATION):
        raise ValueError('incomplete implementation identity')
    for name, digest in freeze['implementation'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('decoder implementation changed: ' + name)
    paths = {}
    for field in ('tables', 'calibration_results', 'flips'):
        name = freeze[field]
        if not isinstance(name, str) or Path(name).name != name or name in ('.', '..'):
            raise ValueError('freeze requires local relative filenames')
        paths[field] = path.parent / name
        if sha(paths[field]) != freeze['files'].get(name):
            raise ValueError('frozen artifact changed: ' + name)
    profile = freeze['profile']
    if profile not in ('MCS8', 'MCS10'):
        raise ValueError('unsupported frozen profile')
    report = json.loads(paths['calibration_results'].read_text())
    cal = report['calibrations'][profile]
    digest = hashlib.sha256(table_bytes(paths['tables'])).hexdigest()
    if (cal.get('calibration_pass') is not True or cal['tables_sha256'] != digest
            or report['tables_sha256'] != digest):
        raise ValueError('unqualified or mismatched calibration')
    receiver = SuppliedReceiver(paths['tables'], profile)
    receiver.bundle.flips[:] = d.bits(np.load(paths['flips'], allow_pickle=False), (2, 18432))
    receiver.qualified = True
    return receiver, profile


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--freeze', type=Path, required=True)
    ap.add_argument('--scan', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    if a.out.exists():
        raise ValueError('output already exists')
    receiver, profile = load_frozen(a.freeze)
    scan = json.loads((a.scan / 'RESULTS.json').read_text())
    ledger, detail = VideoLedger(), []
    for row in scan['rows']:
        i = row['window']
        location = {'window': i}
        if not row['accepted'] or row['modulation']['order'] != receiver.p['qam']:
            ledger.gap(location, 'acquisition/modulation reject')
            continue
        data = np.load(a.scan / f'burst-{i:03d}.npy', allow_pickle=False)
        fch = receiver.fch(data)
        trusted = row['marker_magnitude_pass'] and sum(v['replica_disagreements'] for v in fch) <= 32
        recognized = {'00110': 'MCS8', '11001': 'MCS10'}.get(row['marker_unqualified'])
        if trusted and recognized and recognized != profile:
            ledger.gap(location, 'FCH marker conflicts with frozen profile')
            continue
        for half in (0, 1):
            where = {'window': i, 'half': half}
            try:
                result = receiver.bundle.decode_bank(data[2+12*half:14+12*half], half)
            except ValueError as error:
                ledger.gap(where, str(error))
                detail.append({**where, 'valid': False, 'error': str(error)})
                continue
            ledger.add(where, result)
            detail.append({**where, 'valid': True, 'sequence': result['sequence'],
                           'port': result['port'], 'payload_bytes': len(result['payload']),
                           'ldpc_iterations': [v['iterations'] for v in result['ldpc']]})
    a.out.mkdir(parents=True, exist_ok=False)
    (a.out / 'port4-video.bin').write_bytes(ledger.video)
    (a.out / 'GAP-LEDGER.json').write_text(json.dumps(ledger.events, indent=2) + '\n')
    summary = dict(status='COMPLETE' if ledger.valid else 'NO_VALID_BANKS',
                   frozen_calibration_sha256=sha(a.freeze), profile=profile,
                   scan_sha256=sha(a.scan / 'RESULTS.json'), refit=False,
                   source_byte_labels_used=False, valid_banks=ledger.valid,
                   port4_bytes=len(ledger.video),
                   gap_events=sum(e['type'] == 'gap' for e in ledger.events), detail=detail)
    (a.out / 'RESULTS.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'detail'}, indent=2))
    if not ledger.valid:
        raise ValueError('no validated banks; inspect rejection report')


if __name__ == '__main__':
    main()
