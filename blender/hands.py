"""
Builds the first-person gloved hand: one continuous organic mesh, an armature with finger bones, and skin weights.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P blender/hands.py

Output: public/hands/hand.glb (a RIGHT hand; the app mirrors it for the left) and previews in blender/previews/hand_*.png

Rest pose (Blender space, metres): wrist at the origin, fingers along +Y, palm facing -Z, thumb toward -X.
Bones: hand (root), forearm (the wrist stub, so the wrist can bend), f0..f3 (index..pinky) x 3 joints, t x 3 (thumb).
Every finger bone's local +Z points out of the back of the hand, so a NEGATIVE rotation about local X curls it.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Quaternion, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib

OUT = os.path.join(os.path.dirname(HERE), 'public', 'hands')
PREV = os.path.join(HERE, 'previews')
K = 0.56   # visible radius of a metaball element relative to its `radius`

# ---------------------------------------------------------------- anatomy
def splay(deg):
    a = math.radians(deg)
    return Vector((math.sin(a), math.cos(a), 0))

FINGERS = [   # name, knuckle position, direction, segment lengths, base radius
    ('f0', Vector((-0.0275, 0.092, 0.000)), splay(-6), [0.040, 0.024, 0.021], 0.0112),
    ('f1', Vector((-0.0085, 0.098, 0.001)), splay(-1), [0.044, 0.027, 0.022], 0.0116),
    ('f2', Vector((0.0105, 0.094, 0.000)), splay(5), [0.040, 0.025, 0.021], 0.0109),
    ('f3', Vector((0.0280, 0.084, -0.002)), splay(12), [0.031, 0.019, 0.018], 0.0098),
]
THUMB = ('t', Vector((-0.027, 0.020, -0.010)), Vector((-0.62, 0.70, -0.30)).normalized(), [0.038, 0.030, 0.025], 0.0138)
WRIST_BACK = Vector((0, -0.065, 0))


def chain(base, d, lens):
    pts = [base.copy()]
    for l in lens:
        pts.append(pts[-1] + d * l)
    return pts


# ---------------------------------------------------------------- surface from metaballs
def capsule(mb, a, b, r, stiff=2.0):
    el = mb.elements.new(type='CAPSULE')
    el.co = (a + b) / 2
    el.size_x = max(1e-4, (b - a).length / 2)
    el.radius = r / K
    el.stiffness = stiff
    el.rotation = Vector((1, 0, 0)).rotation_difference((b - a).normalized())


def ball(mb, p, r):
    el = mb.elements.new(type='BALL')
    el.co = p
    el.radius = r / K


def build_surface():
    mb = bpy.data.metaballs.new('hand_mb')
    mb.resolution = 0.0016
    mb.render_resolution = 0.0016
    mb.threshold = 0.6
    for name, base, d, lens, r in FINGERS + [THUMB]:
        pts = chain(base, d, lens)
        for i in range(3):
            capsule(mb, pts[i], pts[i + 1], r * (0.94 ** i))
        ball(mb, pts[3], r * 0.86)
    # palm: struts from the wrist to each knuckle fuse into a slab, plus the two heel pads
    for name, base, d, lens, r in FINGERS:
        capsule(mb, Vector((base.x * 0.55, 0.012, -0.002)), base, 0.0135)
    capsule(mb, Vector((-0.018, 0.012, -0.006)), THUMB[1] + THUMB[2] * 0.012, 0.0145)     # thenar (thumb pad)
    capsule(mb, Vector((0.022, 0.014, -0.006)), Vector((0.029, 0.066, -0.005)), 0.0125)   # hypothenar
    capsule(mb, Vector((-0.012, 0.03, -0.004)), Vector((0.012, 0.03, -0.004)), 0.012)     # fill the centre
    capsule(mb, WRIST_BACK, Vector((0, 0.014, -0.001)), 0.0235)                           # wrist stub
    ob = bpy.data.objects.new('hand_mb', mb)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.metaballs.remove(mb)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # flatten the hand a little: real palms are wider than they are thick
    for v in bm.verts:
        if v.co.y < 0.085:
            t = min(1.0, max(0.0, (0.085 - v.co.y) / 0.03))
            v.co.z *= 1.0 - 0.08 * t
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    return me


# ---------------------------------------------------------------- rigid glove details
def detail(bm_all, bm, mat_index, group, records):
    """Append a detail piece; remember which bone its vertices follow."""
    n0 = len(bm_all.verts)
    tmp = bpy.data.meshes.new('d'); bm.to_mesh(tmp); bm.free()
    f0 = len(bm_all.faces)
    bm_all.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    bm_all.verts.ensure_lookup_table(); bm_all.faces.ensure_lookup_table()
    for f in bm_all.faces[f0:]:
        f.material_index = mat_index
    records.append((n0, len(bm_all.verts), group))


def blob(center, scale, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=1.0)
    M = Matrix.Translation(center) @ (rot.to_matrix().to_4x4() if rot else Matrix.Identity(4)) @ Matrix.Diagonal((*scale, 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return bm


def ring(center, major, minor, axis='Y', sx=1.0, sz=1.0):
    bm = bmesh.new()
    seg, sub = 28, 8
    vs = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(sub):
            b = 2 * math.pi * j / sub
            r = major + minor * math.cos(b)
            row.append(bm.verts.new((r * math.cos(a) * sx, minor * math.sin(b) * 2.2, r * math.sin(a) * sz)))
        vs.append(row)
    for i in range(seg):
        for j in range(sub):
            bm.faces.new((vs[i][j], vs[(i + 1) % seg][j], vs[(i + 1) % seg][(j + 1) % sub], vs[i][(j + 1) % sub]))
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return bm


# ---------------------------------------------------------------- build
def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(1e-9, ab.length_squared)))
    return (p - (a + ab * t)).length


def main():
    lib.clear_scene()
    os.makedirs(OUT, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    skin = build_surface()

    def mat(name, col, rough, metal=0.0):
        m = bpy.data.materials.new(name); m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
        m.diffuse_color = (*col, 1); m.roughness = rough
        return m
    mats = [mat('glove_fabric', (0.16, 0.17, 0.18), 0.92), mat('glove_leather', (0.07, 0.07, 0.075), 0.6), mat('glove_guard', (0.035, 0.035, 0.04), 0.4)]

    bm = bmesh.new(); bm.from_mesh(skin); bpy.data.meshes.remove(skin)
    bm.normal_update()
    n_skin = len(bm.verts)
    # palm side and fingertips are leather, the back is knit fabric
    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 1 if (f.normal.z < -0.1 and c.y > -0.005) else 0
        f.smooth = True
    records = []
    for name, base, d, lens, r in FINGERS:                              # moulded knuckle guards
        detail(bm, blob(base + Vector((0, -0.004, r * 1.02)), (r * 0.82, r * 1.0, r * 0.3)), 2, 'hand', records)
    detail(bm, blob(Vector((0.002, 0.048, 0.0148)), (0.021, 0.017, 0.003)), 2, 'hand', records)   # back-of-hand panel
    detail(bm, ring(Vector((0, -0.004, -0.0005)), 0.0262, 0.0026, sz=0.9), 2, 'hand', records)   # wrist strap
    detail(bm, blob(Vector((0.0, -0.004, 0.0245)), (0.009, 0.007, 0.003)), 2, 'hand', records)   # strap tab
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new('hand')
    bm.to_mesh(me)
    for m in mats:
        me.materials.append(m)

    # ---- armature
    arm_d = bpy.data.armatures.new('HandRig')
    arm = bpy.data.objects.new('HandRig', arm_d)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    segs = {}        # bone name -> list of (a, b) used for weighting
    parent_of = {}
    def bone(name, a, b, parent=None, connect=False):
        eb = arm_d.edit_bones.new(name)
        eb.head = a; eb.tail = b
        eb.align_roll(Vector((0, 0, 1)))
        if parent:
            eb.parent = arm_d.edit_bones[parent]; eb.use_connect = connect
        parent_of[name] = parent
        segs.setdefault(name, []).append((a.copy(), b.copy()))
    bone('hand', Vector((0, 0, 0)), Vector((0, 0.05, 0)))
    bone('forearm', Vector((0, 0, 0)), WRIST_BACK, 'hand')
    for name, base, d, lens, r in FINGERS + [THUMB]:
        pts = chain(base, d, lens)
        for i in range(3):
            bone('%s_%d' % (name, i), pts[i], pts[i + 1], 'hand' if i == 0 else '%s_%d' % (name, i - 1), i > 0)
        segs['hand'].append((Vector((base.x * 0.55, 0.012, -0.002)), base.copy()))   # the palm follows the hand bone
    segs['hand'] += [(Vector((0.022, 0.014, -0.006)), Vector((0.029, 0.066, -0.005))), (Vector((-0.018, 0.012, -0.006)), THUMB[1].copy())]
    bpy.ops.object.mode_set(mode='OBJECT')

    ob = bpy.data.objects.new('hand', me)
    bpy.context.scene.collection.objects.link(ob)
    groups = {n: ob.vertex_groups.new(name=n) for n in segs}

    # ---- skin weights: nearest bone, blended with its neighbour in the chain across each joint
    def related(a, b):
        return parent_of.get(a) == b or parent_of.get(b) == a
    for v in me.vertices[:n_skin]:
        p = v.co
        ds = sorted((min(seg_dist(p, a, b) for a, b in ss), n) for n, ss in segs.items())
        d1, n1 = ds[0]
        second = next(((d, n) for d, n in ds[1:] if related(n1, n)), None)
        if second and second[0] < d1 + 0.012:
            w1 = 1.0 / (d1 + 0.0015) ** 4; w2 = 1.0 / (second[0] + 0.0015) ** 4
            groups[n1].add([v.index], w1 / (w1 + w2), 'REPLACE'); groups[second[1]].add([v.index], w2 / (w1 + w2), 'REPLACE')
        else:
            groups[n1].add([v.index], 1.0, 'REPLACE')
    for n0, n1, g in records:
        groups[g].add(list(range(n0, n1)), 1.0, 'REPLACE')

    ob.parent = arm
    mod = ob.modifiers.new('Armature', 'ARMATURE'); mod.object = arm
    wn = ob.modifiers.new('wn', 'WEIGHTED_NORMAL'); wn.keep_sharp = False

    bpy.context.view_layer.update()
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print('HAND verts=%d tris=%d' % (len(me.vertices), tris))

    # ---- previews: rest pose, then a grip pose to check the rig
    lo, hi = Vector((-0.09, -0.07, -0.05)), Vector((0.06, 0.17, 0.04))
    lib.render_view(os.path.join(PREV, 'hand_top.png'), lo, hi, (0, 0, 1), size=(700, 900))
    lib.render_view(os.path.join(PREV, 'hand_palm.png'), lo, hi, (0, 0, -1), size=(700, 900))
    lib.render_view(os.path.join(PREV, 'hand_q.png'), lo, hi, (-0.7, -0.5, 0.6), size=(900, 800))
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
        if pb.name[0] == 'f' and pb.name[1].isdigit():
            pb.rotation_euler.x = -[1.0, 1.3, 0.8][int(pb.name[-1])]
        elif pb.name.startswith('t_'):
            pb.rotation_euler.x = -[0.3, 0.5, 0.5][int(pb.name[-1])]
    bpy.context.view_layer.update()
    lib.render_view(os.path.join(PREV, 'hand_grip.png'), Vector((-0.09, -0.07, -0.09)), Vector((0.06, 0.13, 0.04)), (-0.9, -0.2, 0.3), size=(900, 800))
    lib.render_view(os.path.join(PREV, 'hand_grip2.png'), Vector((-0.09, -0.07, -0.09)), Vector((0.06, 0.13, 0.04)), (0.5, 0.6, -0.6), size=(900, 800))
    for pb in arm.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()

    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'hand.glb'), export_format='GLB', export_yup=True, export_apply=False,
                              use_selection=False, export_cameras=False, export_lights=False, export_animations=False, export_skins=True)
    print('HAND wrote public/hands/hand.glb')


main()
