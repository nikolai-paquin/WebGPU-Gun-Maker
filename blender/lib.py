"""
Part-authoring library for the modular weapon pipeline.

Blender space used by ALL part scripts (metres):
    +Y = muzzle direction (forward)    +Z = up    +X = shooter's right
Exported to glTF/three.js as:  forward = -Z, up = +Y, right = +X.

A part is a python function decorated with @part(...) that receives a Builder `b`
and creates geometry, sockets (attach points for child parts) and fx markers.
The part's ORIGIN (0,0,0) is the point that snaps onto the parent's socket.
"""
import bpy, bmesh, math, os, random
from mathutils import Matrix, Vector, Euler, noise

# name: (base colour, metallic, roughness, alpha)
MATS = {
    'primary':   ((0.050, 0.052, 0.056), 0.15, 0.55, 1.0),  # main body finish (recolourable in app)
    'secondary': ((0.022, 0.022, 0.024), 0.0, 0.78, 1.0),   # black polymer furniture
    'metal':     ((0.070, 0.070, 0.075), 0.9, 0.40, 1.0),   # dark steel / phosphate
    'bare':      ((0.560, 0.570, 0.590), 1.0, 0.28, 1.0),   # bright steel (bolt, pins)
    'accent':    ((0.900, 0.250, 0.040), 0.0, 0.50, 1.0),   # small markings, selector dots
    'brass':     ((0.780, 0.570, 0.220), 1.0, 0.30, 1.0),   # cartridge cases
    'copper':    ((0.720, 0.380, 0.200), 1.0, 0.35, 1.0),   # bullet tips
    'rubber':    ((0.012, 0.012, 0.012), 0.0, 0.95, 1.0),   # butt pads, grip inserts
    'lens':      ((0.100, 0.250, 0.350), 0.0, 0.05, 0.35),  # optic / light glass
    'window':    ((0.150, 0.130, 0.110), 0.0, 0.25, 0.45),  # translucent smoke polymer (mag windows)
    'emit':      ((1.000, 0.150, 0.080), 0.0, 0.30, 1.0),   # LED / emitter faces
    'mark':      ((0.780, 0.780, 0.760), 0.0, 0.60, 1.0),   # paint-filled markings and lettering
    'wood':      ((0.230, 0.110, 0.055), 0.0, 0.50, 1.0),
    'flesh':     ((0.420, 0.030, 0.035), 0.0, 0.22, 1.0),   # wet, glossy creature flesh
    'bone':      ((0.780, 0.720, 0.600), 0.0, 0.42, 1.0),   # teeth, horns, claws
    'lacquer':   ((0.560, 0.035, 0.040), 0.3, 0.30, 1.0),   # glossy red painted metal; stays red in the app   # oiled walnut; always wood in the app, whatever the furniture finish
}

REGISTRY = {}   # id -> dict(meta..., fn=callable)
ORDER = []


def part(id, name, slot, fits=None, mods=None, props=None, base=None, desc=""):
    """Register a part.
    id    unique snake_case id, also the GLB file name
    name  display name
    slot  slot type this part occupies (receiver, barrel, handguard, muzzle, stock, grip,
          magazine, optic, rail, accessory, slide)
    fits  list of context tags; the part fits a socket if `fits` is empty or shares a tag with the socket
    mods  fractional stat modifiers, e.g. {"recoil": -0.15, "adsTime": 0.05}
    props free-form extra data (magSize, zoom, reticle, laserColor, ...)
    base  receivers only: base stat block
    """
    def deco(fn):
        group = fn.__module__.split('.')[-1]
        REGISTRY[id] = dict(id=id, name=name, slot=slot, group=group, fits=list(fits or []),
                            mods=dict(mods or {}), props=dict(props or {}), base=base, desc=desc, fn=fn)
        ORDER.append(id)
        return fn
    return deco


def _mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    col, metal, rough, alpha = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*col, 1.0)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Alpha'].default_value = alpha
    if name == 'emit':
        bsdf.inputs['Emission Color'].default_value = (*col, 1.0)
        bsdf.inputs['Emission Strength'].default_value = 4.0
    m.diffuse_color = (*col, alpha)
    m.metallic = metal
    m.roughness = rough
    return m


def _rot(rot):
    return Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()


def _xf(loc, rot):
    return Matrix.Translation(Vector(loc)) @ _rot(rot)


_AXIS = {  # rotation taking local +Z to the requested axis
    'Z': Matrix.Identity(4),
    'Y': Matrix.Rotation(math.radians(-90), 4, 'X'),
    'X': Matrix.Rotation(math.radians(90), 4, 'Y'),
}


# Global smoothness of the catalogue. Edges get a wider, three-step round instead of a tight two-step chamfer, and
# round parts get enough segments that their silhouettes read as curves. Raise these for hero renders.
BEVEL_SCALE = 1.45

# Build quality. The bake stage builds each part twice: 'high' (very smooth, the bake source) and 'low' (single
# chamfers, authored segment counts, the mesh that ships) and bakes the difference into a normal map.
#   bevel_segs   steps in every edge round          min_round  segments for small / large round parts
#   sharp        face angle (degrees) above which an edge is shaded hard
QUALITY = 'mid'
LEVELS = {
    'low':  dict(bevel_segs=1, min_round=(0, 0), sharp=62),
    'mid':  dict(bevel_segs=3, min_round=(36, 56), sharp=34),
    'high': dict(bevel_segs=4, min_round=(64, 96), sharp=34),
}


def _level(node=None):
    """Only the main body is baked; moving pieces (bolt, cartridges) keep real geometry at 'mid' in a low build."""
    if QUALITY == 'low' and (node or 'body') != 'body':
        return LEVELS['mid']
    return LEVELS[QUALITY]


def _round_segs(segs, radius, node=None):
    """Round parts authored with a 'round' segment count (>= 16) are refined; deliberate polygons (hex, octagon) are kept."""
    small, large = _level(node)['min_round']
    if segs < 16 or radius < 0.004:
        return segs
    return max(segs, small if radius < 0.03 else large)


class Builder:
    def __init__(self, meta, base=None):
        self.meta = meta
        self.id = meta['id']
        self.col = bpy.context.scene.collection
        self.root = bpy.data.objects.new(self.id, None)
        self.root.empty_display_size = 0.01
        self.col.objects.link(self.root)
        if base is not None:
            self.root.matrix_world = base
        self.objs = []      # mesh objects (pre-join)
        self.sockets = []   # dict(name, slot, tags, default, label, obj)
        self.fxs = []
        self.final = []     # joined mesh objects

    # ------------------------------------------------------------------ internals
    def _add(self, name, bm, loc, rot, mat, bevel, node, pre=None):
        me = bpy.data.meshes.new(name)
        if pre is not None:
            bmesh.ops.transform(bm, matrix=pre, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(_mat(mat))
        ob = bpy.data.objects.new(name, me)
        self.col.objects.link(ob)
        ob.parent = self.root
        ob.matrix_basis = _xf(loc, rot)
        ob['bevel'] = float(bevel)
        ob['node'] = node or 'body'
        self.objs.append(ob)
        return ob

    # ------------------------------------------------------------------ primitives
    def box(self, name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat='primary', bevel=0.0012, node=None):
        """Axis-aligned box. size=(x,y,z) full extents, loc = CENTRE."""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
        return self._add(name, bm, loc, rot, mat, bevel, node)

    def cyl(self, name, r, length, loc=(0, 0, 0), axis='Y', mat='metal', segs=24, bevel=0.0006,
            r2=None, rot=(0, 0, 0), node=None):
        """Cylinder / cone. loc = CENTRE, `axis` = direction of its length. r = radius at the
        -axis end, r2 = radius at the +axis end (defaults to r)."""
        segs = _round_segs(segs, max(r, r2 or r), node)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                              radius1=r, radius2=r if r2 is None else r2, depth=length)
        return self._add(name, bm, loc, rot, mat, bevel, node, pre=_AXIS[axis])

    def tube(self, name, r, r_in, length, loc=(0, 0, 0), axis='Y', mat='metal', segs=24, bevel=0.0005,
             rot=(0, 0, 0), node=None):
        """Hollow cylinder (open bore). loc = CENTRE."""
        segs = _round_segs(segs, r, node)
        bm = bmesh.new()
        h = length / 2
        rings = []
        for rad, z in ((r, -h), (r, h), (r_in, h), (r_in, -h)):
            rings.append([bm.verts.new((rad * math.cos(2 * math.pi * i / segs),
                                        rad * math.sin(2 * math.pi * i / segs), z)) for i in range(segs)])
        for k in range(4):
            a, c = rings[k], rings[(k + 1) % 4]
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new((a[i], a[j], c[j], c[i]))
        return self._add(name, bm, loc, rot, mat, bevel, node, pre=_AXIS[axis])

    def profile(self, name, pts, width, loc=(0, 0, 0), rot=(0, 0, 0), mat='primary', bevel=0.0012, node=None, round=0.0):
        """Side-silhouette extrusion: `pts` is a 2D polygon [(y, z), ...] (any winding, may be concave),
        extruded along X, centred, total thickness `width`. Best tool for receivers, grips, stocks, mags.
        round > 0 pillows the two side faces with a large multi-segment radius (e.g. 0.004-0.008) so the part
        is not a flat slab; keep it below half the width and below the smallest feature of the outline."""
        bm = bmesh.new()
        h = width / 2
        vs = [bm.verts.new((-h, y, z)) for (y, z) in pts]
        face = bm.faces.new(vs)
        res = bmesh.ops.extrude_face_region(bm, geom=[face])
        ev = [e for e in res['geom'] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(width, 0, 0), verts=ev)
        if round > 0:
            rim = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-7]
            try:
                bmesh.ops.bevel(bm, geom=rim, offset=min(round, h * 0.95), offset_type='OFFSET', segments=5,
                                profile=0.5, affect='EDGES', clamp_overlap=True)
            except Exception as ex:
                print('profile round failed', name, ex)
        return self._add(name, bm, loc, rot, mat, bevel, node)

    def loft(self, name, sections, loc=(0, 0, 0), rot=(0, 0, 0), mat='primary', bevel=0.0, node=None, segs=6, interp=3):
        """Body skinned through rounded-rectangle cross-sections placed along Y. THE tool for shaped, non-slab
        forms: receivers that taper and round over, stocks, grips with palm swell, handguards, optic housings.
        sections: list of dicts, ordered by y, each
            dict(y=, w=, h=, r=, z=0.0, x=0.0, rt=None, rb=None)
          y  station along the part;  w, h  full width (X) and height (Z);  z, x  centre offset
          r  corner radius (r >= min(w,h)/2 gives an oval/round section);  rt / rb override top / bottom radii
        Sections are interpolated smoothly (`interp` extra stations between each pair), so 4-8 sections describe
        a flowing shape. Ends are capped flat. Use rot to run the loft along another axis (e.g. a raked grip)."""
        def val(sec, k, d=0.0):
            v = sec.get(k)
            return d if v is None else v
        keys = [dict(y=s['y'], w=s['w'], h=s['h'], z=val(s, 'z'), x=val(s, 'x'),
                     rt=val(s, 'rt', val(s, 'r', 0.002)), rb=val(s, 'rb', val(s, 'r', 0.002))) for s in sections]
        def cr(p0, p1, p2, p3, t):
            return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
        st = []
        for i in range(len(keys) - 1):
            k0, k1, k2, k3 = keys[max(0, i - 1)], keys[i], keys[i + 1], keys[min(len(keys) - 1, i + 2)]
            for j in range(interp + 1):
                t = j / (interp + 1)
                st.append({k: (k1[k] + (k2[k] - k1[k]) * t if k == 'y' else cr(k0[k], k1[k], k2[k], k3[k], t)) for k in k1})
        st.append(dict(keys[-1]))
        bm = bmesh.new()
        rings = []
        for sc in st:
            w2, h2 = max(1e-4, sc['w'] / 2), max(1e-4, sc['h'] / 2)
            ring = []
            for ci, (sx, sz, rr) in enumerate(((1, 1, sc['rt']), (-1, 1, sc['rt']), (-1, -1, sc['rb']), (1, -1, sc['rb']))):
                r = max(1e-5, min(rr, w2, h2))
                cx, cz = sx * (w2 - r), sz * (h2 - r)
                a0 = ci * math.pi / 2
                for k in range(segs + 1):
                    a = a0 + (math.pi / 2) * k / segs
                    ring.append(bm.verts.new((sc['x'] + cx + r * math.cos(a), sc['y'], sc['z'] + cz + r * math.sin(a))))
            rings.append(ring)
        n = len(rings[0])
        for a, c in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], c[j], c[i]))
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        return self._add(name, bm, loc, rot, mat, bevel, node)

    def organic(self, name, elements, loc=(0, 0, 0), rot=(0, 0, 0), mat='flesh', res=0.003, smooth=2,
                wrinkle=0.0, wrinkle_scale=70.0, node=None):
        """Organic, sculpt-like form: overlapping blobs fuse into one smooth skin (flesh, muscle, gums, tentacles,
        bulging casings). `elements` is a list of
            ('ball', (x, y, z), radius)   or   ('capsule', (x, y, z), (x, y, z), radius)
        Radii are the visible surface radii in metres; where elements overlap they blend and swell slightly.
        res      voxel size of the skin (0.003 is fine for forms 0.1-0.4 m; smaller = more triangles)
        wrinkle  depth in metres of procedural folds/veins pushed into the surface (0.0005-0.0015 reads as flesh)
        Do cuts (eye sockets, a mouth gap) with b.cut afterwards. Returns the object."""
        mb = bpy.data.metaballs.new(name)
        mb.resolution = res
        mb.render_resolution = res
        mb.threshold = 0.6
        K = 0.56
        for e in elements:
            if e[0] == 'ball':
                el = mb.elements.new(type='BALL')
                el.co = Vector(e[1]); el.radius = e[2] / K
            else:
                a, c = Vector(e[1]), Vector(e[2])
                el = mb.elements.new(type='CAPSULE')
                el.co = (a + c) / 2
                el.size_x = max(1e-4, (c - a).length / 2)
                el.radius = e[3] / K
                el.rotation = Vector((1, 0, 0)).rotation_difference((c - a).normalized())
        tmp = bpy.data.objects.new(name + '_mb', mb)
        self.col.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp); bpy.data.metaballs.remove(mb)
        bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=res * 0.1)
        for _ in range(smooth):
            bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        if wrinkle > 0:
            bm.normal_update()
            for v in bm.verts:
                p = v.co * wrinkle_scale
                n = noise.noise(p) * 0.6 + abs(noise.noise(p * 2.3)) * 0.8 - 0.3      # soft bulges plus creases
                v.co += v.normal * (n * wrinkle)
        return self._add(name, bm, loc, rot, mat, 0.0, node)

    def fang(self, name, base, tip, r, bend=(0, 0, 0), mat='bone', segs=10, rings=7, node=None):
        """Curved, pointed tooth / horn / claw from `base` (centre of its root) to `tip`, root radius r.
        `bend` offsets the middle of its length (metres), giving the hook."""
        a, c = Vector(base), Vector(tip)
        m = (a + c) / 2 + Vector(bend)
        bm = bmesh.new()
        prev = None
        up = Vector((0.31, 0.52, 0.8)).normalized()
        for i in range(rings + 1):
            t = i / rings
            p = (1 - t) ** 2 * a + 2 * (1 - t) * t * m + t ** 2 * c
            d = (2 * (1 - t) * (m - a) + 2 * t * (c - m)).normalized()
            x = d.cross(up).normalized(); y = d.cross(x).normalized()
            rad = max(r * (1 - t) ** 0.8, r * 0.02)
            ring = [bm.verts.new(p + x * (rad * math.cos(2 * math.pi * k / segs)) + y * (rad * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
            if prev:
                for k in range(segs):
                    j = (k + 1) % segs
                    bm.faces.new((prev[k], prev[j], ring[j], ring[k]))
            else:
                bm.faces.new(list(reversed(ring)))
            prev = ring
        bm.faces.new(prev)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        return self._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0, node)

    def stadium(self, name, length, width, depth, loc=(0, 0, 0), long='Y', deep='X', mat='metal', bevel=0.0, node=None, segs=8):
        """Rounded-end slot shape (a box with semicircular ends). loc = CENTRE. `long` = axis of its length,
        `deep` = axis it is extruded along. Mostly used as a cutter: M-LOK slots, vents, lightening cuts,
        sling slots: b.cut(body, b.stadium('slot', 0.032, 0.007, 0.06, (0, 0.1, 0)))"""
        bm = bmesh.new()
        r = width / 2
        half = max(0.0, length / 2 - r)
        pts = []
        for k in range(segs + 1):
            a = -math.pi / 2 + math.pi * k / segs
            pts.append((half + r * math.cos(a), r * math.sin(a)))
        for k in range(segs + 1):
            a = math.pi / 2 + math.pi * k / segs
            pts.append((-half + r * math.cos(a), r * math.sin(a)))
        vs = [bm.verts.new((u, v, -depth / 2)) for (u, v) in pts]
        face = bm.faces.new(vs)
        res = bmesh.ops.extrude_face_region(bm, geom=[face])
        bmesh.ops.translate(bm, vec=(0, 0, depth), verts=[e for e in res['geom'] if isinstance(e, bmesh.types.BMVert)])
        ax = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}
        u, w = ax[long], ax[deep]
        v = w.cross(u)
        M = Matrix((u, v, w)).transposed().to_4x4()
        return self._add(name, bm, loc, (0, 0, 0), mat, bevel, node, pre=M)

    def screw(self, name, loc, axis='X', r=0.003, height=0.0016, mat='metal', kind='hex', node=None):
        """Fastener head with a recessed drive. loc = centre of the head's BASE; it stands up along +axis
        (use rot-free axes 'X','Y','Z' or '-X','-Y','-Z'). kind: 'hex', 'torx' (6-point), 'slot'."""
        neg = axis.startswith('-')
        ax = axis[-1]
        d = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}[ax] * (-1 if neg else 1)
        c = Vector(loc) + d * (height / 2)
        head = self.cyl(name, r, height, tuple(c), axis=ax, mat=mat, segs=16, bevel=height * 0.3, node=node)
        tip = Vector(loc) + d * (height - height * 0.35)
        if kind == 'slot':
            cutter = self.box(name + '_c', (r * 2.4, r * 0.32, height) if ax == 'Z' else ((height, r * 2.4, r * 0.32) if ax == 'X' else (r * 2.4, height, r * 0.32)),
                              tuple(tip + d * (height * 0.3)), bevel=0)
        else:
            cutter = self.cyl(name + '_c', r * (0.55 if kind == 'hex' else 0.5), height, tuple(tip + d * (height * 0.3)), axis=ax, segs=6, bevel=0)
        return self.cut(head, cutter)

    def text(self, name, string, size, loc, side='right', depth=0.0003, mat='mark', node=None, align='CENTER'):
        """Raised lettering / markings (selector labels, model name, serial, warnings). `size` = cap height in
        metres (typically 0.0025-0.006). loc = centre of the text, ON the surface. side = which way it faces:
        'right' (+X face, reads muzzle-to-the-right), 'left' (-X face), 'top' (+Z, read from behind), 'rear' (-Y).
        Costs ~150 triangles per character: use for a handful of short labels, not paragraphs."""
        cu = bpy.data.curves.new(name, 'FONT')
        cu.body = string
        cu.size = size * 1.38
        cu.extrude = depth
        cu.align_x = align
        cu.align_y = 'CENTER'
        cu.resolution_u = 2
        tmp = bpy.data.objects.new(name + '_f', cu)
        self.col.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
        basis = {'right': ((0, 1, 0), (0, 0, 1), (1, 0, 0)), 'left': ((0, -1, 0), (0, 0, 1), (-1, 0, 0)),
                 'top': ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 'rear': ((1, 0, 0), (0, 0, 1), (0, -1, 0))}[side]
        M = Matrix([Vector(v) for v in basis]).transposed().to_4x4()
        me.transform(M)
        me.materials.clear(); me.materials.append(_mat(mat))
        ob = bpy.data.objects.new(name, me)
        self.col.objects.link(ob)
        ob.parent = self.root
        ob.matrix_basis = Matrix.Translation(Vector(loc))
        ob['bevel'] = 0.0
        ob['node'] = node or 'body'
        self.objs.append(ob)
        return ob

    def subd(self, target, levels=1):
        """Catmull-Clark subdivision of one primitive: turns a blocky cage (box / profile / loft) into a soft,
        organic form. Good for grip bodies, cheek rests, rubber pads. Do cuts AFTER subdividing. Returns target."""
        mod = target.modifiers.new('subd', 'SUBSURF')
        mod.levels = levels
        mod.render_levels = levels
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        new = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
        target.modifiers.clear()
        old = target.data
        target.data = new
        bpy.data.meshes.remove(old)
        target['bevel'] = 0.0
        return target

    def lathe(self, name, pts, loc=(0, 0, 0), axis='Y', mat='metal', segs=24, bevel=0.0, rot=(0, 0, 0), node=None):
        """Solid of revolution: `pts` = [(along_axis, radius), ...] ordered along the axis. Ends are capped.
        Good for barrels with steps, suppressors, scope bodies (solid), bullets."""
        segs = _round_segs(segs, max(p[1] for p in pts), node)
        bm = bmesh.new()
        rings = []
        for (z, rad) in pts:
            rad = max(rad, 1e-5)
            rings.append([bm.verts.new((rad * math.cos(2 * math.pi * i / segs),
                                        rad * math.sin(2 * math.pi * i / segs), z)) for i in range(segs)])
        for k in range(len(rings) - 1):
            a, c = rings[k], rings[k + 1]
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new((a[i], a[j], c[j], c[i]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        return self._add(name, bm, loc, rot, mat, bevel, node, pre=_AXIS[axis])

    # ------------------------------------------------------------------ operations
    def cut(self, target, cutter):
        """Boolean-subtract `cutter` (any primitive made with this builder) from `target`.
        The cutter is consumed. Returns target. Cut BEFORE relying on bevels (bevels are applied at export)."""
        mod = target.modifiers.new('cut', 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = cutter
        mod.solver = 'EXACT'
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        new = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
        target.modifiers.clear()
        old = target.data
        target.data = new
        bpy.data.meshes.remove(old)
        if len(target.data.materials) == 0:
            target.data.materials.append(_mat('primary'))
        self.objs.remove(cutter)
        cm = cutter.data
        bpy.data.objects.remove(cutter)
        bpy.data.meshes.remove(cm)
        return target

    def mirror_x(self, ob, name=None):
        """Duplicate `ob` mirrored across the YZ plane (left/right symmetry). Returns the copy."""
        me = ob.data.copy()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.transform(bm, matrix=ob.matrix_basis, verts=bm.verts)
        bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=bm.verts)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        cp = bpy.data.objects.new(name or ob.name + '_m', me)
        self.col.objects.link(cp)
        cp.parent = self.root
        cp['bevel'] = ob['bevel']
        cp['node'] = ob['node']
        self.objs.append(cp)
        return cp

    def rail(self, name, length, loc=(0, 0, 0), rot=(0, 0, 0), mat='metal', node=None):
        """Picatinny rail section. loc = rear-bottom-centre; runs +Y for `length`; 21.2 mm wide;
        TOP SURFACE at z = +0.0095 above loc. Rotate with rot=(0,0,0) top, (0,180,0) bottom,
        (0,90,0) right side (+X), (0,-90,0) left side."""
        M = _xf(loc, rot)
        n = max(1, int(length / 0.010))
        used = n * 0.010 - 0.0048
        y0 = (length - used) / 2
        obs = []
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.0156, length, 0.0055), verts=bm.verts)
        bmesh.ops.translate(bm, vec=(0, length / 2, 0.00275), verts=bm.verts)
        for i in range(n):
            t = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.0212, 0.0052, 0.0042), verts=t['verts'])
            bmesh.ops.translate(bm, vec=(0, y0 + i * 0.010 + 0.0026, 0.0074), verts=t['verts'])
        ob = self._add(name, bm, (0, 0, 0), (0, 0, 0), mat, 0.0005, node)
        ob.matrix_basis = M
        return ob

    # ------------------------------------------------------------------ imported (scanned / AI-generated) geometry
    def scan(self, name, source, piece, origin=(0, 0, 0), node=None):
        """A textured piece of an imported gun, prepared by blender/scan_prep.py (blender/imports/<source>.parts.blend).
        The mesh is used as it is: no bevels, no bake, its own UVs. `origin` is the gun-space point that becomes this
        part's origin. All pieces of one source share one texture set, listed in the manifest as maps.color / maps.orm."""
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'imports', source + '.parts.blend')
        with bpy.data.libraries.load(path) as (src, dst):
            if piece not in src.meshes:
                raise KeyError('%s has no piece %r (has %s)' % (source, piece, list(src.meshes)))
            dst.meshes = [piece]
        me = dst.meshes[0]
        me.name = name
        me.transform(Matrix.Translation(-Vector(origin)))
        mat = bpy.data.materials.get('scan')
        if mat is None:
            mat = me.materials[0]
            mat.name = 'scan'
        me.materials.clear()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        self.col.objects.link(ob)
        ob.parent = self.root
        ob['bevel'] = 0.0
        ob['node'] = node or 'body'
        ob['raw'] = True
        self.objs.append(ob)
        self.meta['scan'] = source
        return ob

    # ------------------------------------------------------------------ markers
    def socket(self, name, loc, slot, rot=(0, 0, 0), tags=None, default=None, label=None):
        """Attach point for a child part. Child origin lands on `loc` with the socket's orientation.
        name    unique within this part (exported as empty `socket_<name>`)
        slot    slot type accepted here
        tags    context tags this socket provides (matched against child `fits`)
        default part id mounted here in the default build (None = empty by default)"""
        e = bpy.data.objects.new('socket_' + name, None)
        e.empty_display_size = 0.008
        self.col.objects.link(e)
        e.parent = self.root
        e.matrix_basis = _xf(loc, rot)
        self.sockets.append(dict(name=name, slot=slot, tags=list(tags or []), default=default,
                                 label=label or name.replace('_', ' ').title(), obj=e))
        return e

    def fx(self, name, loc, rot=(0, 0, 0)):
        """Effect marker (exported as empty `fx_<name>`): muzzle, eject, sight, emit."""
        e = bpy.data.objects.new('fx_' + name, None)
        e.empty_display_size = 0.005
        self.col.objects.link(e)
        e.parent = self.root
        e.matrix_basis = _xf(loc, rot)
        self.fxs.append(dict(name=name, obj=e))
        return e

    # ------------------------------------------------------------------ finalize
    def finalize(self):
        """Bevel, smooth and join all primitives into one mesh per node group."""
        groups = {}
        for ob in self.objs:
            groups.setdefault(ob['node'], []).append(ob)
        tris = 0
        lo = Vector((1e9, 1e9, 1e9))
        hi = Vector((-1e9, -1e9, -1e9))
        for node, obs in groups.items():
            raws = [o for o in obs if o.get('raw')]
            obs = [o for o in obs if not o.get('raw')]
            if raws:        # imported geometry: joined and smoothed, otherwise untouched (keeps its UVs)
                out = bmesh.new()
                for ob in raws:
                    out.from_mesh(ob.data)
                mat0 = raws[0].data.materials[0]
                for ob in raws:
                    me = ob.data
                    bpy.data.objects.remove(ob)
                    bpy.data.meshes.remove(me)
                for f in out.faces:
                    f.smooth = True
                    tris += len(f.verts) - 2
                for e in out.edges:
                    e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(38))
                for v in out.verts:
                    for i in range(3):
                        lo[i] = min(lo[i], v.co[i])
                        hi[i] = max(hi[i], v.co[i])
                name = ((self.id + '_body') if node == 'body' else node) + ('_scan' if obs else '')
                me = bpy.data.meshes.new(name)
                out.to_mesh(me)
                out.free()
                me.materials.append(mat0)
                ob = bpy.data.objects.new(name, me)
                self.col.objects.link(ob)
                ob.parent = self.root
                self.final.append(ob)
            if not obs:
                continue
            lvl = _level(node)
            out = bmesh.new()
            mats = []
            tints = []
            for ob in obs:
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                w = ob['bevel']
                if w > 0:
                    edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(28)]
                    if edges:
                        try:
                            bmesh.ops.bevel(bm, geom=edges, offset=w * BEVEL_SCALE, offset_type='OFFSET', segments=lvl['bevel_segs'],
                                            profile=0.5, affect='EDGES', clamp_overlap=True)
                        except Exception as ex:
                            print('bevel failed', ob.name, ex)
                bmesh.ops.transform(bm, matrix=ob.matrix_basis, verts=bm.verts)
                tmp = bpy.data.meshes.new('tmp')
                bm.to_mesh(tmp)
                bm.free()
                m = ob.data.materials[0] if ob.data.materials else _mat('primary')
                if m not in mats:
                    mats.append(m)
                idx = mats.index(m)
                n0 = len(out.faces)
                out.from_mesh(tmp)
                out.faces.ensure_lookup_table()
                tint = random.random()
                for f in out.faces[n0:]:
                    f.material_index = idx
                    f.tag = False
                    tints.append((f, tint))
                bpy.data.meshes.remove(tmp)
                me = ob.data
                bpy.data.objects.remove(ob)
                bpy.data.meshes.remove(me)
            for f in out.faces:
                f.smooth = True
                tris += len(f.verts) - 2
            for e in out.edges:
                e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(lvl['sharp']))
            # Wear mask in vertex colours (exported as COLOR_0, read by the app's detail shader):
            #   R = 1 on thin faces that sit on a convex edge (bevel strips, rail teeth, small raised detail):
            #       where paint and finish rub off first.   B = random value per primitive for subtle variation.
            col = out.loops.layers.color.new('Col')
            tint_of = {f: t for f, t in tints}
            for f in out.faces:
                longest = max((e.calc_length() for e in f.edges), default=1.0)
                thin = f.calc_area() / max(longest, 1e-6) < 0.004
                convex = any(len(e.link_faces) == 2 and e.is_convex and e.calc_face_angle(0) > math.radians(16) for e in f.edges)
                r = 1.0 if (thin and convex) else 0.0
                t = tint_of.get(f, 0.5)
                for lp in f.loops:
                    lp[col] = (r, 1.0, t, 1.0)
            for v in out.verts:
                for i in range(3):
                    lo[i] = min(lo[i], v.co[i])
                    hi[i] = max(hi[i], v.co[i])
            name = (self.id + '_body') if node == 'body' else node
            me = bpy.data.meshes.new(name)
            out.to_mesh(me)
            out.free()
            for m in mats:
                me.materials.append(m)
            ob = bpy.data.objects.new(name, me)
            self.col.objects.link(ob)
            ob.parent = self.root
            # face-area weighted normals keep large flats flat next to bevels (applied on export)
            wn = ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
            wn.keep_sharp = True
            wn.weight = 100
            self.final.append(ob)
        self.objs = []
        self.tris = tris
        self.bbox = (lo, hi)
        return self

    def all_objects(self):
        return [self.root] + self.final + [s['obj'] for s in self.sockets] + [f['obj'] for f in self.fxs]


def to_three(v):
    """Blender (x,y,z) -> three.js (x, z, -y), rounded."""
    return [round(v[0], 5), round(v[2], 5), round(-v[1], 5)]


def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            coll.remove(d)


def build_part(pid, base=None):
    meta = REGISTRY[pid]
    b = Builder(meta, base)
    meta['fn'](b)
    b.finalize()
    return b


# ---------------------------------------------------------------------- rendering
def _setup_render(w, h, transparent, clay):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA' if transparent else 'RGB'
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'SINGLE' if clay else ('TEXTURE' if bpy.data.materials.get('scan') else 'MATERIAL')
    sh.single_color = (0.78, 0.79, 0.80)
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.show_object_outline = True
    sh.object_outline_color = (0, 0, 0)
    sh.show_shadows = False
    sh.show_specular_highlight = True
    try:
        sc.display.render_aa = '8'
    except Exception:
        pass
    if sc.world is None:
        sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.42, 0.43, 0.45)
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass


def render_view(path, lo, hi, direction=(1, 0, 0), size=(960, 540), transparent=False, clay=False):
    """Orthographic render fitting the bbox [lo,hi] (world space) seen from `direction`."""
    _setup_render(size[0], size[1], transparent, clay)
    sc = bpy.context.scene
    cam_d = bpy.data.cameras.new('cam')
    cam_d.type = 'ORTHO'
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    d = Vector(direction).normalized()
    c = (Vector(lo) + Vector(hi)) / 2
    q = (-d).to_track_quat('-Z', 'Y')
    cam.rotation_euler = q.to_euler()
    cam.location = c + d * 5.0
    right = q @ Vector((1, 0, 0))
    up = q @ Vector((0, 1, 0))
    ex = ey = 0.0
    for x in (lo[0], hi[0]):
        for y in (lo[1], hi[1]):
            for z in (lo[2], hi[2]):
                p = Vector((x, y, z)) - c
                ex = max(ex, abs(p.dot(right)))
                ey = max(ey, abs(p.dot(up)))
    aspect = size[0] / size[1]
    cam_d.ortho_scale = max(2 * ex, 2 * ey * aspect) * 1.12 + 0.004
    cam_d.clip_start = 0.01
    cam_d.clip_end = 20
    sc.camera = cam
    sc.render.filepath = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cam_d)
