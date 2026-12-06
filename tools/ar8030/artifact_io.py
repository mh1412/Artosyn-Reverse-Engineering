"""Portable input and integrity helpers; no radio or network access."""
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_TABLE = ROOT / 'tables' / 'decoder_tables.json.gz'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def table_bytes(path):
    path = Path(path)
    return gzip.decompress(path.read_bytes()) if path.suffix == '.gz' else path.read_bytes()


def load_capture(path):
    import numpy as np
    path = Path(path)
    meta = json.loads(path.with_suffix('.json').read_text())
    if (meta.get('sample_rate') != 32000000 or meta.get('complete') is not True
            or meta.get('overflows', 0) != 0 or meta.get('discontinuities', 0) != 0):
        raise ValueError('incomplete/discontinuous capture or unsupported sample rate')
    settings = meta.get('settings')
    if (not isinstance(settings, list) or len(settings) != 1
            or not isinstance(settings[0], dict)
            or not isinstance(settings[0].get('bandwidth'), (int, float))
            or settings[0]['bandwidth'] < 18900000):
        raise ValueError('one complete full-bandwidth channel required')
    samples = np.load(path, mmap_mode='r', allow_pickle=False)
    if samples.ndim == 2 and samples.shape[0] == 1:
        samples = samples[0]
    if samples.ndim != 1 or not np.iscomplexobj(samples) or len(samples) < 100000:
        raise ValueError('expected complex IQ with shape (N,) or (1,N)')
    for offset in range(0, len(samples), 1048576):
        if not np.isfinite(samples[offset:offset + 1048576]).all():
            raise ValueError('nonfinite IQ samples')
    return samples, meta
