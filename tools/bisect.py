#!/usr/bin/env python3
"""bisect.py — ddmin over the 53 zero-filled answers: which subset makes the driver ask 0x2080a026?

Predicate: after boot, total_refusals > 0 (all-zero gives 1 refusal: 0x2080a026; echo baseline gives 0).
Writes results to $KF_WHACK_DIR/bisect.jsonl.
"""
import json, re, time
import whack

ECHO = [l for l in (whack.STATE / 'answers.tsv.baseline-echo').read_text().splitlines() if l.strip()]
OUT = whack.STATE / 'bisect.jsonl'

def sizes():
    d = {}
    for l in whack.last_boot():
        m = re.search(r'RMCTL cmd=(0x[0-9a-f]+) size=(\d+)', l)
        if m: d.setdefault(m.group(1), []).append(int(m.group(2)))
    return {k: max(set(v), key=v.count) for k, v in d.items()}

SZ = sizes()
CMDS = [l.split()[0] for l in ECHO]
ZERO = {c: '%s %x hex %s' % (c, SZ[c], '00' * SZ[c]) for c in CMDS}

def boot_once(subset):
    lines = [ZERO[l.split()[0]] if l.split()[0] in subset else l for l in ECHO]
    whack.write_answers(lines)
    r = whack.boot()
    run = any('Booted -> Running' in l for l in whack.last_boot())
    return {'refusals': r['total_refusals'], 'last': r['last_refusal'], 'running': run, 'halted': r['halted']}

CACHE = {}
def test(subset):
    key = frozenset(subset)
    if key in CACHE: return CACHE[key]
    for attempt in range(3):
        res = boot_once(set(subset))
        if res['refusals'] > 0 or res['running']: break
        print('unclear, retry', res, flush=True)
    res['subset_len'] = len(subset)
    res['attempt'] = attempt + 1
    with OUT.open('a') as f: f.write(json.dumps({'cmds': sorted(subset), **res}) + '\n')
    print(('ABNORMAL' if res['refusals'] else 'normal  '), 'n=%d' % len(subset), 'refusals', res['refusals'], 'last', res['last'], 'running', res['running'], flush=True)
    CACHE[key] = res['refusals'] > 0
    return CACHE[key]

def partition(s, n):
    k = (len(s) + n - 1) // n
    return [s[i:i+k] for i in range(0, len(s), k)]

def main():
    S = list(CMDS)
    assert test(S), 'all-zero must be abnormal'
    n = 2
    while len(S) >= 2:
        chunks = partition(S, n)
        found = False
        for c in chunks:
            if test(c):
                S = c; n = 2; found = True; break
        if found: continue
        for c in chunks:
            comp = [x for x in S if x not in set(c)]
            if comp and test(comp):
                S = comp; n = max(n - 1, 2); found = True; break
        if found: continue
        if n >= len(S): break
        n = min(len(S), 2 * n)
    print('FINAL SUBSET', S, flush=True)
    whack.write_answers(ECHO)

if __name__ == '__main__':
    main()
