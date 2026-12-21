#!/usr/bin/env python3
"""harvest_headers.py — download NVIDIA ctrl ABI headers and index them.

The 0x56 whack-a-mole needs candidates for the next refused control. NVIDIA's public
open-gpu-kernel-modules headers are the reference for what a control is and what its
params look like:

  - the control id and its NAME        (#define NV..._CTRL_CMD_... (0x...))
  - the params struct                  (typedef struct NV..._PARAMS { ... })
  - constants / enum values around it  (other #defines with that prefix)

Usage:
  python3 harvest_headers.py fetch            # download + cache all ctrl headers
  python3 harvest_headers.py index            # write tools/controls.json
  python3 harvest_headers.py find 0x208081ea  # what is known about one control
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = 'NVIDIA/open-gpu-kernel-modules'
BRANCH = os.environ.get('KF_HEADER_BRANCH', 'main')
CACHE = Path(os.environ.get('KF_HEADER_CACHE', '/tmp/kf-ctrl-headers'))
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'controls.json'

DIRS = [
    'src/common/sdk/nvidia/inc/ctrl/ctrl2080',
    'src/common/sdk/nvidia/inc/ctrl/ctrl0073',
]

CMD_RE = re.compile(r'#define\s+(NV\w*_CTRL_CMD_\w+)\s+\(?\s*(0x[0-9a-fA-F]+)U?\s*\)?')
STRUCT_RE = re.compile(r'typedef\s+struct\s+(NV\w*PARAMS)\s*\{(.*?)\}\s*(NV\w*PARAMS)?\s*;', re.S)
DEF_RE = re.compile(r'#define\s+(NV\w+)\s+\(?\s*(0x[0-9a-fA-F]+|\d+)U?\s*\)?')


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'kf-harvest'})
    return urllib.request.urlopen(req, timeout=60).read()


def fetch():
    CACHE.mkdir(parents=True, exist_ok=True)
    jobs = []
    for d in DIRS:
        url = 'https://api.github.com/repos/%s/contents/%s?ref=%s' % (REPO, d, BRANCH)
        try:
            items = json.loads(_get(url))
        except Exception as e:
            print('list fail', d, e); continue
        for it in items:
            if it.get('type') == 'file' and it['name'].endswith('.h'):
                jobs.append((it['name'], it['download_url']))
    print('files:', len(jobs))

    def one(j):
        name, url = j
        p = CACHE / name
        if p.exists() and p.stat().st_size > 0:
            return name
        try:
            p.write_bytes(_get(url)); return name
        except Exception as e:
            print('dl fail', name, e); return None

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, jobs))
    print('cached', len(list(CACHE.glob('*.h'))))


def index():
    cmds = {}
    structs = {}
    for p in sorted(CACHE.glob('*.h')):
        t = p.read_text(errors='ignore')
        for m in CMD_RE.finditer(t):
            cmds.setdefault(int(m.group(2), 16), {'name': m.group(1), 'file': p.name})
        for m in STRUCT_RE.finditer(t):
            structs[m.group(1)] = ' '.join(m.group(2).split())
    out = {}
    for val, info in cmds.items():
        base = info['name'].rsplit('_CMD_', 1)[-1]
        cand = [s for s in structs if base in s]
        out['0x%08x' % val] = {
            'name': info['name'], 'file': info['file'],
            'struct': cand[0] if cand else None,
            'fields': (structs.get(cand[0]) or '')[:1200] if cand else None,
        }
    OUT.write_text(json.dumps(out, indent=1))
    print('controls:', len(out), '->', OUT)


def find(cmd: str):
    if not OUT.exists():
        print('run index first'); return
    t = json.loads(OUT.read_text())
    c = t.get(cmd.lower())
    if not c:
        print('not found in index:', cmd); return
    print(c['name'], '|', c['file'])
    if c.get('fields'):
        print('struct', c.get('struct'))
        print(c['fields'][:1200])
    p = CACHE / c['file']
    if p.exists():
        t2 = p.read_text(errors='ignore')
        stem = c['name'].rsplit('_CMD_', 1)[-1]
        for m in DEF_RE.finditer(t2):
            if stem.split('_')[0] in m.group(1) or stem.split('_')[0][:4] in m.group(1):
                print(' ', m.group(1), '=', m.group(2))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'help'
    if cmd == 'fetch': fetch()
    elif cmd == 'index': index()
    elif cmd == 'find': find(sys.argv[2])
    else: print(__doc__)
