#!/usr/bin/env python3
"""Checks that a remodelled group still plugs into everything else.

    python3 harness/check_compat.py <group>

Compares public/parts/manifest.<group>.json against the v1 baseline (blender/parts_v1/manifest.v1.json):
every part id must still exist with the same slot / fits / mods / props / base, every socket must keep its name,
slot, tags, default and position (within 1 mm), fx markers must stay within 3 mm, and special nodes must remain.
"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
group = sys.argv[1]
old = {p['id']: p for p in json.load(open(os.path.join(ROOT, 'blender/parts_v1/manifest.v1.json')))['parts'] if p['group'] == group}
new = {p['id']: p for p in json.load(open(os.path.join(ROOT, 'public/parts/manifest.%s.json' % group)))['parts']}
bad = []
dist = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5
for pid, o in old.items():
    n = new.get(pid)
    if not n:
        bad.append('%s: part missing' % pid); continue
    for k in ('slot', 'fits', 'mods', 'props', 'base'):
        if o[k] != n[k]: bad.append('%s: %s changed (%r -> %r)' % (pid, k, o[k], n[k]))
    ns = {s['name']: s for s in n['sockets']}
    for s in o['sockets']:
        t = ns.get(s['name'])
        if not t: bad.append('%s: socket %s missing' % (pid, s['name'])); continue
        for k in ('slot', 'tags', 'default'):
            if s[k] != t[k]: bad.append('%s: socket %s %s changed' % (pid, s['name'], k))
        if dist(s['pos'], t['pos']) > 0.001: bad.append('%s: socket %s moved %.1f mm' % (pid, s['name'], dist(s['pos'], t['pos']) * 1000))
    nf = {f['name']: f for f in n['fx']}
    for f in o['fx']:
        t = nf.get(f['name'])
        if not t: bad.append('%s: fx %s missing' % (pid, f['name']))
        elif dist(f['pos'], t['pos']) > 0.003: bad.append('%s: fx %s moved %.1f mm' % (pid, f['name'], dist(f['pos'], t['pos']) * 1000))
    special = lambda p: sorted(x for x in p['nodes'] if x.startswith(('anim_', 'round_')))
    if special(o) != special(n): bad.append('%s: special nodes changed (%s -> %s)' % (pid, special(o), special(n)))
    if n['tris'] > 40000: bad.append('%s: %d triangles, over the 40k cap' % (pid, n['tris']))
for pid in new:
    if pid not in old: print('note: new part %s' % pid)
print('\n'.join('!! ' + b for b in bad) if bad else 'compat OK: %d parts match the v1 interface' % len(old))
print('triangles: %d total, largest %s' % (sum(p['tris'] for p in new.values()), max(new.values(), key=lambda p: p['tris'])['id']))
sys.exit(1 if bad else 0)
