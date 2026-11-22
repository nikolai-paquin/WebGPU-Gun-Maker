"""Recipe for the Tripo bolt-action sniper (sniper_tri.glb). Source axes: +X muzzle, +Z up, shooter's right = -Y."""
from mathutils import Matrix

SOURCE = 'sniper_tri.glb'
SCALE = 1.15                      # the export is normalised to 1 m long; the real rifle is about 1.15 m
BORE = (-0.0205, -0.0085, 0.1190)  # source point that becomes the gun origin: bore axis at the front face of the action
# gun = SCALE * (-(ys - by), xs - bx, zs - bz)
TO_GUN = Matrix(((0, -SCALE, 0, SCALE * BORE[1]), (SCALE, 0, 0, -SCALE * BORE[0]), (0, 0, SCALE, -SCALE * BORE[2]), (0, 0, 0, 1)))


def classify(p):
    lo, hi, c = p.lo, p.hi, p.c
    if lo.x > -0.045:                                   # ---- in front of the action
        if lo.z >= 0.138 and hi.x < 0.13: return 'scope'
        if hi.z <= 0.075 or (lo.x >= 0.2 and hi.z <= 0.105 and hi.x < 0.43): return 'bipod'
        if hi.x <= 0.215 and hi.z <= 0.135: return 'handguard'
        return 'barrel'
    if lo.z >= 0.138 and hi.z > 0.15: return 'scope'
    if c.x < -0.23 and not (lo.y >= 0.009 and lo.z > 0.075 and lo.x > -0.27): return 'stock'
    if -0.15 < lo.x and hi.x < -0.04 and lo.z < 0.05 and c.z < 0.065: return 'magazine'
    if lo.y >= 0.008 and lo.z > 0.09 and lo.x > -0.16: return 'sidecar'
    if hi.y <= -0.03 and -0.21 < lo.x and hi.x < -0.16: return 'bolt'
    return 'receiver'
