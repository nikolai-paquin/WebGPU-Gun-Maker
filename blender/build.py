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
import bpy, sys, os, json, importlib, traceback, glob, math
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


_cycles_ready = False


def _setup_cycles():
    global _cycles_ready
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    if not _cycles_ready:
        try:
            prefs = bpy.context.preferences.addons['cycles'].preferences
            prefs.compute_device_type = 'METAL'
            prefs.get_devices()
            for d in prefs.devices:
                d.use = True
            sc.cycles.device = 'GPU'
        except Exception as ex:
            print('cycles GPU unavailable, baking on CPU:', ex)
        _cycles_ready = True
    else:
        try:
            sc.cycles.device = 'GPU'
        except Exception:
            pass
    sc.cycles.use_denoising = False


DRACO = True           # --no-draco: write uncompressed geometry
BAKE_NORMALS = False   # --bake-normals: also build the high version and bake a tangent-space normal map from it


def bake_maps(pid, b):
    """Bake stage. `b` is the LOW build of the part. Builds the HIGH version alongside it, unwraps the low body and bakes
    an ambient-occlusion map (public/parts/maps/<id>_ao.webp). With --bake-normals it also builds the HIGH version and
    bakes a tangent-space normal map from it (<id>_n.webp); on these parts that adds little, because the low mesh already
    shades its chamfers smoothly, so it is off by default. Only the main body is baked; other nodes keep real geometry."""
    body = next((o for o in b.final if o.name.endswith('_body')), None)
    if body is None or len(body.data.polygons) == 0:
        return None
    hb = None
    if BAKE_NORMALS:
        lib.QUALITY = 'high'
        try:
            hb = lib.build_part(pid)
        finally:
            lib.QUALITY = 'low'
    highs = hb.final if hb else []
    vl = bpy.context.view_layer
    vl.update()

    def select(objs, active):
        for o in bpy.data.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        vl.objects.active = active

    # UV unwrap: islands split at the same angle the low mesh shades hard, so no hard edge sits inside an island
    select([body], body)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(lib.LEVELS['low']['sharp']), island_margin=0.012, area_weight=0.0)
    bpy.ops.object.mode_set(mode='OBJECT')

    lo, hi = b.bbox
    size = 1024 if (hi - lo).length >= 0.15 else 512
    _setup_cycles()
    sc = bpy.context.scene
    os.makedirs(os.path.join(OUT, 'maps'), exist_ok=True)
    out = {}
    for kind, tag, samples in ((('NORMAL', 'n', 4),) if BAKE_NORMALS else ()) + (('AO', 'ao', 40),):
        img = bpy.data.images.new('%s_%s' % (pid, tag), size, size, alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        added = []
        for m in body.data.materials:
            n = m.node_tree.nodes.new('ShaderNodeTexImage')
            n.image = img
            m.node_tree.nodes.active = n
            added.append((m.node_tree, n))
        sc.cycles.samples = samples
        if kind == 'NORMAL':
            for o in highs:
                o.hide_render = False
            select(highs + [body], body)
            bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, cage_extrusion=0.0012, max_ray_distance=0.0035,
                                margin=6, normal_space='TANGENT')
        else:
            for o in highs:             # occlusion of the shipped mesh itself, with its neighbours (bolt, rounds) in place
                o.hide_render = True
            select([body], body)
            bpy.ops.object.bake(type='AO', use_selected_to_active=False, margin=6)
        path = os.path.join(OUT, 'maps', '%s_%s.webp' % (pid, tag))
        img.filepath_raw = path
        img.file_format = 'WEBP'
        img.save(quality=88)
        out['normal' if kind == 'NORMAL' else 'ao'] = 'parts/maps/%s_%s.webp' % (pid, tag)
        for nt, n in added:
            nt.nodes.remove(n)
        bpy.data.images.remove(img)
    for o in (hb.all_objects() if hb else []):
        me = o.data if o.type == 'MESH' else None
        bpy.data.objects.remove(o)
        if me:
            bpy.data.meshes.remove(me)
    out['size'] = size
    return out


def build_group(group, only=None, render=True, bake=False):
    entries = []
    errors = []
    for pid in ORDER:
        meta = REGISTRY[pid]
        if meta['group'] != group:
            continue
        if only and pid not in only:
            continue
        lib.clear_scene()
        maps = None
        try:
            lib.QUALITY = 'low' if bake else 'mid'
            b = lib.build_part(pid)
            scan = meta.get('scan')
            if scan:    # imported textured part: ships its own texture set (made by harness/scan-textures.mjs), nothing to bake
                maps = dict(color='parts/maps/%s_color.webp' % scan, orm='parts/maps/%s_orm.webp' % scan,
                            relief='parts/maps/%s_normal.webp' % scan, size=4096)   # relief = normal map without tangents
            elif bake:
                maps = bake_maps(pid, b)
        except Exception as ex:
            traceback.print_exc()
            errors.append((pid, str(ex)))
            continue
        finally:
            lib.QUALITY = 'mid'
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
        # make sure the wear mask is the colour attribute the exporter picks up (the bake stage can change the active one)
        for ob in b.final:
            ca = ob.data.color_attributes
            if 'Col' in ca:
                ca.active_color = ca['Col']
                ca.render_color_index = list(ca.keys()).index('Col')
        path = os.path.join(OUT, pid + '.glb')
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=True,
                                  use_selection=False, export_cameras=False, export_lights=False,
                                  export_animations=False, export_vertex_color='ACTIVE', export_all_vertex_colors=False,
                                  export_tangents=bool(maps and maps.get("normal")), export_texcoords=True,
                                  export_image_format='NONE',   # textures ship as separate WebP files, never inside a GLB
                                  # Draco: ~10x smaller geometry; decoded back to plain floats in the browser
                                  export_draco_mesh_compression_enable=DRACO, export_draco_mesh_compression_level=6,
                                  export_draco_position_quantization=14, export_draco_normal_quantization=10,
                                  export_draco_texcoord_quantization=14 if meta.get('scan') else 12, export_draco_color_quantization=8)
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
            maps=maps,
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
    group = None; only = []; asm = None; sets = {}; out = None; render = True; bake = False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--group': group = argv[i + 1]; i += 1
        elif a == '--only': only.append(argv[i + 1]); i += 1
        elif a == '--assemble': asm = argv[i + 1]; i += 1
        elif a == '--set': k, v = argv[i + 1].split('=', 1); sets[k] = v; i += 1
        elif a == '--out': out = argv[i + 1]; i += 1
        elif a == '--no-render': render = False
        elif a == '--bake': bake = True
        elif a == '--no-draco': globals()['DRACO'] = False
        elif a == '--bake-normals': bake = True; globals()['BAKE_NORMALS'] = True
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
        errs += build_group(g, only or None, render, bake)
    merge()
    if errs:
        sys.exit(1)


main()
