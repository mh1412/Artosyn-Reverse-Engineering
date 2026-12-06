"""Check all distributed decoder artifacts before use. Standard library only."""
import json
from artifact_io import ROOT, sha, table_bytes
import hashlib


def main():
    manifest = json.loads((ROOT / 'SHA256.json').read_text())
    for name, record in manifest['files'].items():
        path = ROOT / name
        if path.stat().st_size != record['bytes'] or sha(path) != record['sha256']:
            raise ValueError('artifact mismatch: ' + name)
    raw = table_bytes(ROOT / 'tables/decoder_tables.json.gz')
    if hashlib.sha256(raw).hexdigest() != manifest['tables_uncompressed_sha256']:
        raise ValueError('decompressed table identity mismatch')
    print('PASS:', len(manifest['files']), 'files; exact original table bytes after decompression')


if __name__ == '__main__':
    main()
