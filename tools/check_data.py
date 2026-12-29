#!/usr/bin/env python3
"""Check that every data file listed in data/manifest.json matches its SHA-256.
Run after changing data files; tools/prepare_data.py rewrites the manifest."""
import hashlib, json, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent / 'data'
m = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
entries = list(m['datasets']) + list(m.get('coverage', {}).values()) + [m[k] for k in ('cycling', 'estimates') if k in m] + m.get('estimatesMore', [])
bad = 0
for e in entries:
    f = root / e['file']
    if not f.exists():
        print('MISSING', e['file']); bad += 1; continue
    h = hashlib.sha256(f.read_bytes()).hexdigest()
    ok = h == e['sha256']
    bad += not ok
    print(('OK      ' if ok else 'CHANGED ') + e['file'])
sys.exit(1 if bad else 0)
