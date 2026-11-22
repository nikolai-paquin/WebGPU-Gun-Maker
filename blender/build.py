"""
Build weapon parts to GLB + manifest, or assemble a preview of a whole gun.

  bash blender/run.sh --group smg                 # build every part in blender/parts/smg.py
  bash blender/run.sh --group smg --only smg_barrel_std
  bash blender/run.sh --group all
  bash blender/run.sh --assemble smg_receiver_vx9                     # default build preview
  bash blender/run.sh --assemble smg_receiver_vx9 --set optic=opt_holo --set stock=NONE --out mygun

Outputs
  public/parts/<id>.glb, public/parts/thumbs/<id>.png, public/parts/manifest.<group>.json,
  public/parts/manifest.json (merged), blender/previews/<id>.png (side + 3/4 for review),
  blender/previews/asm_<name>.png (assemblies)
"""
import bpy, sys, os, json, importlib, traceback, glob
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lib
from lib import REGISTRY, ORDER

OUT = os.path.join(ROOT, 'public', 'parts')
PREV = os.path.join(HERE, 'previews')
GROUPS = sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(HERE, 'parts', '*.py'))
                if not os.path.basename(p).startswith(('_', 'ztest')))


def load(groups):
    for g in groups:
        try:
            importlib.import_module('parts.' + g)
        except Exception:
            print('!! failed to import group', g)
            traceback.print_exc()


def world_bbox(builders):
    lo = Vector((1e9, 1e9, 1e9)); hi = Vector((-1e9, -1e9, -1e9))
    for b in builders:
        for ob in b.final:
            for v in ob.data.vertices:
                p = ob.matrix_world @ v.co
                for i in range(3):
                    lo[i] = min(lo[i], p[i]); hi[i] = max(hi[i], p[i])
    return lo, hi


def build_group(group, only=None, render=True):
    entries = []
    errors = []
    for pid in ORDER:
        meta = REGISTRY[pid]
        if meta['group'] != group:
            continue
        if only and pid not in only:
            continue
        lib.clear_scene()
        try:
            b = lib.build_part(pid)
        except Exception as ex:
            traceback.print_exc()
            errors.append((pid, str(ex)))
            continue
        bpy.context.view_layer.update()
        lo, hi = b.bbox
        if render:
            try:
                lib.render_view(os.path.join(PREV, pid + '.png'), lo, hi, (1, 0, 0))
                lib.render_view(os.path.join(PREV, pid + '_q.png'), lo, hi, (0.75, 0.7, 0.45))
                lib.render_view(os.path.join(OUT, 'thumbs', pid + '.png'), lo, hi, (0.9, 0.35, 0.3),
                                size=(320, 200), transparent=True, clay=True)
            except Exception:
                traceback.print_exc()
        path = os.path.join(OUT, pid + '.glb')
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=True,
                                  use_selection=False, export_cameras=False, export_lights=False,
                                  export_animations=False, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
        entries.append(dict(
            id=pid, name=meta['name'], slot=meta['slot'], group=group, fits=meta['fits'], mods=meta['mods'],
            props=meta['props'], base=meta['base'], desc=meta['desc'],
            file='parts/%s.glb' % pid, thumb='parts/thumbs/%s.png' % pid,
            sockets=[dict(name=s['name'], slot=s['slot'], tags=s['tags'], default=s['default'], label=s['label'],
                          pos=lib.to_three(s['obj'].matrix_basis.translation)) for s in b.sockets],
            fx=[dict(name=f['name'], pos=lib.to_three(f['obj'].matrix_basis.translation)) for f in b.fxs],
            nodes=[ob.name for ob in b.final],
            bbox=dict(min=[round(lo.x, 4), round(lo.z, 4), round(-hi.y, 4)], max=[round(hi.x, 4), round(hi.z, 4), round(-lo.y, 4)]),
            tris=b.tris,
        ))
        print('OK  %-34s tris=%-6d size(mm) x=%d y=%d z=%d' % (pid, b.tris, (hi.x - lo.x) * 1000, (hi.y - lo.y) * 1000, (hi.z - lo.z) * 1000))
    gpath = os.path.join(OUT, 'manifest.%s.json' % group)
    if only and os.path.exists(gpath):
        old = json.load(open(gpath))['parts']
        new_ids = {e['id'] for e in entries}
        order = [p['id'] for p in old]
        merged = {p['id']: p for p in old}
        for e in entries:
            merged[e['id']] = e
            if e['id'] not in order:
                order.append(e['id'])
        entries = [merged[i] for i in order]
    json.dump(dict(group=group, parts=entries), open(gpath, 'w'), indent=1)
    for pid, err in errors:
        print('!! ERROR %s: %s' % (pid, err))
    return errors


def merge():
    parts = []
    for g in GROUPS:
        p = os.path.join(OUT, 'manifest.%s.json' % g)
        if os.path.exists(p):
            parts += json.load(open(p))['parts']
    json.dump(dict(version=1, parts=parts), open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1)
    print('manifest.json: %d parts' % len(parts))


def fits(part, sock, ctx=()):
    tags = set(sock['tags']) | set(ctx)
    return part['slot'] == sock['slot'] and (not part['fits'] or bool(set(part['fits']) & tags))


def assemble(root_id, sets, out):
    lib.clear_scene()
    builders = []

    def rec(spec, base, depth=0, ctx=()):
        pid, _, pending = spec.partition('>')   # "rail_long>acc_bipod": chained default
        if pid not in REGISTRY:
            print('  (missing part %s, skipped)' % pid)
            return
        b = lib.build_part(pid, base)
        bpy.context.view_layer.update()
        builders.append(b)
        print('  ' * depth + '- ' + pid)
        for s in b.sockets:
            child = s['default']
            if pending and pending.split('>')[0] in REGISTRY and REGISTRY[pending.split('>')[0]]['slot'] == s['slot']:
                child, pending = pending, ''
            for key in (s['name'], s['slot']):
                if key in sets:
                    child = sets[key]
            if not child or child == 'NONE':
                continue
            inherit = ctx if REGISTRY[pid]['slot'] == 'rail' else ()
            cid = child.split('>')[0]
            if cid in REGISTRY and not fits(REGISTRY[cid], s, inherit):
                print('  !! %s does not fit socket %s (slot=%s tags=%s)' % (child, s['name'], s['slot'], s['tags']))
            bpy.context.view_layer.update()
            rec(child, s['obj'].matrix_world.copy(), depth + 1, s['tags'])

    rec(root_id, None)
    bpy.context.view_layer.update()
    lo, hi = world_bbox(builders)
    name = out or root_id
    lib.render_view(os.path.join(PREV, 'asm_%s.png' % name), lo, hi, (1, 0, 0), size=(1400, 700))
    lib.render_view(os.path.join(PREV, 'asm_%s_q.png' % name), lo, hi, (0.75, 0.7, 0.45), size=(1400, 800))
    lib.render_view(os.path.join(PREV, 'asm_%s_l.png' % name), lo, hi, (-0.8, -0.6, 0.35), size=(1400, 800))
    print('assembly size(mm): length=%d height=%d width=%d' % ((hi.y - lo.y) * 1000, (hi.z - lo.z) * 1000, (hi.x - lo.x) * 1000))
    print('wrote blender/previews/asm_%s.png (+ _q, _l)' % name)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    group = None; only = []; asm = None; sets = {}; out = None; render = True
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--group': group = argv[i + 1]; i += 1
        elif a == '--only': only.append(argv[i + 1]); i += 1
        elif a == '--assemble': asm = argv[i + 1]; i += 1
        elif a == '--set': k, v = argv[i + 1].split('=', 1); sets[k] = v; i += 1
        elif a == '--out': out = argv[i + 1]; i += 1
        elif a == '--no-render': render = False
        i += 1
    os.makedirs(os.path.join(OUT, 'thumbs'), exist_ok=True)
    os.makedirs(PREV, exist_ok=True)
    if asm:
        load(GROUPS)
        assemble(asm, sets, out)
        return
    groups = GROUPS if group in (None, 'all') else [group]
    load(groups)
    errs = []
    for g in groups:
        errs += build_group(g, only or None, render)
    merge()
    if errs:
        sys.exit(1)


main()
