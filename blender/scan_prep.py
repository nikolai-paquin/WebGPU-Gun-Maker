"""
Prepare an AI-generated / scanned gun (one textured GLB) for the part pipeline.

  blender -b --factory-startup -P blender/scan_prep.py -- <name> [--preview]

Reads blender/imports/<name>.glb and blender/imports/<name>.py (the recipe: SCALE, ORIGIN and classify()), welds the mesh,
sorts its loose pieces into named parts, moves everything into gun space (+Y muzzle, +Z up, +X right, metres) and writes
  blender/imports/<name>.parts.blend     one object per part, picked up by lib.Builder.scan()
  blender/imports/<name>_color.jpg       the base-colour texture (converted for the web by harness/scan-textures.mjs)
  blender/previews/scan_<name>_*.png     pieces coloured by part, to check the split (--preview)
"""
import bpy, bmesh, sys, os, importlib.util, math
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index('--') + 1:]
name = argv[0]
IMP = os.path.join(HERE, 'imports')
spec = importlib.util.spec_from_file_location('recipe', os.path.join(IMP, name + '.py'))
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(IMP, R.SOURCE))
src = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
bpy.context.view_layer.objects.active = src; src.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
mat = src.data.materials[0]
img = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image)

bm = bmesh.new(); bm.from_mesh(src.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bm.to_mesh(src.data); bm.free()

# ---- new UV layout. Generated models arrive with every few triangles as their own sliver of texture: neighbouring
# slivers bleed into each other when the texture is filtered, and nothing can be derived from it (no relief, no clean
# material edges). Unwrap into proper charts and re-bake the colour into them.
me = src.data
old_uv = me.uv_layers[0]; old_uv.name = 'src'
new_uv = me.uv_layers.new(name='UVMap', do_init=False); me.uv_layers.active = new_uv
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0015, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')
SIZE = getattr(R, 'TEXTURE', 4096)
baked = bpy.data.images.new(name + '_color', SIZE, SIZE, alpha=False)
nt = mat.node_tree
tex = next(n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == img)
tex.interpolation = 'Cubic'
uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'src'; nt.links.new(uvn.outputs[0], tex.inputs[0])
out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(tex.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], out.inputs[0])
tgt = nt.nodes.new('ShaderNodeTexImage'); tgt.image = baked; nt.nodes.active = tgt
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 4
sc.render.bake.margin = 24; sc.render.bake.margin_type = 'EXTEND'
bpy.ops.object.bake(type='EMIT')
baked.filepath_raw = os.path.join(IMP, name + '_color.jpg'); baked.file_format = 'JPEG'; sc.render.image_settings.quality = 95; baked.save()
# from here on the material is simply: baked texture on the new UVs
me.uv_layers.remove(me.uv_layers['src'])
for n in (uvn, em, tex): nt.nodes.remove(n)
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
nt.links.new(tgt.outputs[0], bsdf.inputs['Base Color']); nt.links.new(bsdf.outputs[0], out.inputs[0])
baked.pack()

bm = bmesh.new(); bm.from_mesh(src.data)
bm.verts.ensure_lookup_table()
comp = {}; comps = []
for v in bm.verts:
    if v.index in comp: continue
    i = len(comps); st = [v]; comp[v.index] = i; vs = []
    while st:
        x = st.pop(); vs.append(x)
        for e in x.link_edges:
            y = e.other_vert(x)
            if y.index not in comp: comp[y.index] = i; st.append(y)
    comps.append(vs)

class Piece:   # bounding box of one loose piece, in SOURCE coordinates
    def __init__(s, i, vs):
        s.i = i; s.n = len(vs)
        s.lo = Vector([min(v.co[k] for v in vs) for k in range(3)]); s.hi = Vector([max(v.co[k] for v in vs) for k in range(3)])
        s.c = (s.lo + s.hi) / 2

label = {}
for i, vs in enumerate(comps):
    label[i] = R.classify(Piece(i, vs))
names = sorted(set(label.values()))
print('PARTS', {n: sum(1 for i in label if label[i] == n) for n in names})

# source -> gun space
M = R.TO_GUN
layer = bm.faces.layers.int.new('part')
for f in bm.faces:
    f[layer] = names.index(label[comp[f.verts[0].index]])
bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
if M.determinant() < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
for n in names:
    k = names.index(n)
    sub = bm.copy()
    bmesh.ops.delete(sub, geom=[f for f in sub.faces if f[sub.faces.layers.int['part']] != k], context='FACES')
    loose = [v for v in sub.verts if not v.link_faces]
    bmesh.ops.delete(sub, geom=loose, context='VERTS')
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    me = bpy.data.meshes.new(n); sub.to_mesh(me)
    lo = [min(v.co[i] for v in sub.verts) for i in range(3)]; hi = [max(v.co[i] for v in sub.verts) for i in range(3)]
    print('PART %-10s faces=%-6d x[%.4f %.4f] y[%.4f %.4f] z[%.4f %.4f]' % (n, len(sub.faces), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    sub.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(ob)
bpy.data.objects.remove(src)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(IMP, name + '.parts.blend'))

if '--preview' in argv:
    import random
    random.seed(5)
    PAL = [(0.85, 0.3, 0.25), (0.3, 0.6, 0.9), (0.4, 0.8, 0.4), (0.9, 0.75, 0.25), (0.7, 0.4, 0.85), (0.3, 0.8, 0.8), (0.9, 0.5, 0.15), (0.6, 0.6, 0.6), (0.95, 0.45, 0.7), (0.5, 0.5, 0.2)]
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    for k, o in enumerate(sorted(obs, key=lambda o: o.name)):
        m = bpy.data.materials.new('p'); m.diffuse_color = (*PAL[k % len(PAL)], 1); o.data.materials.clear(); o.data.materials.append(m)
        print('COLOUR', o.name, PAL[k % len(PAL)])
    sc = bpy.context.scene
    cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam; cd.type = 'ORTHO'
    lo = Vector((1e9,)*3); hi = Vector((-1e9,)*3)
    for o in obs:
        for v in o.data.vertices:
            for i in range(3): lo[i] = min(lo[i], v.co[i]); hi[i] = max(hi[i], v.co[i])
    ctr = (lo + hi) / 2
    sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True
    sc.render.resolution_x = 2200; sc.render.resolution_y = 760; sc.world = bpy.data.worlds.new('w')
    for tag, d in (('right', (1, 0, 0)), ('left', (-1, 0, 0)), ('top', (0, 0, 1)), ('bottom', (0, 0, -1))):
        d = Vector(d); cam.location = ctr + d * 5
        cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y' if abs(d.z) < 0.5 else 'X').to_euler(); cd.ortho_scale = (hi.y - lo.y) * 1.04
        sc.render.filepath = os.path.join(HERE, 'previews', 'scan_%s_%s.png' % (name, tag)); bpy.ops.render.render(write_still=True)
