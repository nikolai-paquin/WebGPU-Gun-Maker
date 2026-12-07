export type Vec3 = [number, number, number];

export interface SocketDef {
  name: string;
  slot: string;
  tags: string[];
  default: string | null;
  label: string;
  pos: Vec3;
}

export interface BaseStats {
  damage: number; fireRate: number; recoil: number; spread: number; adsTime: number;
  mobility: number; range: number; velocity: number; loudness: number;
  modes: string[]; caliber?: string;
  /** v3 weapon-class extras, see harness/CONTRACT.md */
  class?: string; action?: string; cycleTime?: number; pellets?: number; feed?: string; adsSpread?: number;
}

export interface PartDef {
  id: string; name: string; slot: string; group: string;
  fits: string[];
  mods: Record<string, number>;
  props: Record<string, any>;
  base: BaseStats | null;
  desc: string;
  file: string; thumb: string;
  sockets: SocketDef[];
  fx: { name: string; pos: Vec3 }[];
  nodes: string[];
  bbox: { min: Vec3; max: Vec3 };
  tris: number;
  /** Baked maps for the part's main body (see blender/build.py --bake). Paths are relative to the site root. */
  /** Imported (scanned / AI-generated) parts instead carry their own texture set: `color` and `orm` (G roughness, B metalness). */
  maps?: { normal?: string; ao?: string; color?: string; orm?: string; relief?: string; size: number } | null;
}

/** A weapon build is a tree: each node is a part with children keyed by socket name. null = deliberately empty. */
export interface BuildNode {
  part: string;
  children: Record<string, BuildNode | null>;
}

export interface Stats {
  damage: number; fireRate: number; recoil: number; spread: number; adsTime: number;
  mobility: number; range: number; velocity: number; loudness: number;
  magSize: number; reloadTime: number; modes: string[];
  zoom: number; reticle: string; eyeRelief: number; thermal: boolean;
  suppressed: boolean; flash: number;
  canFire: boolean; notes: string[];
  weaponClass: string; action: string; cycleTime: number; pellets: number; feed: string; adsSpread: number;
  /** v4: a visible projectile ('' = instant hit), its drop and blast radius; a beam colour; trigger-hold times. */
  projectile: string; gravity: number; blast: number; beam: string; charge: number; spinUp: number;
  partCount: number;
}
