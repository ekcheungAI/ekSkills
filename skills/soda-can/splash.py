"""Bake the splash once: water thrown up round the can, in extreme slow motion (Blender's own fluid solver).
  blender -b --factory-startup -P splash.py -- --out <dir> [--res 130] [--frames 240] [--slow .04]
One unit is 10 cm. Writes one small mesh file per frame, then removes the solver's own cache."""
import bpy, math, os, sys, argparse, random, shutil, tempfile, time
import numpy as np
from mathutils import Vector
a = argparse.ArgumentParser(); a.add_argument("--out", required=True); a.add_argument("--res", type=int, default=130); a.add_argument("--frames", type=int, default=240)
a.add_argument("--slow", type=float, default=.04); a.add_argument("--up", type=float, default=1); a.add_argument("--mesh", type=int, default=2); o = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
os.makedirs(o.out, exist_ok=True)
if os.listdir(o.out):
    raise SystemExit("Choose a fresh, empty splash output directory.")
cache = tempfile.mkdtemp(prefix="soda-bake-", dir=o.out)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = 24; sc.frame_start, sc.frame_end = 1, o.frames
LO, HI = Vector((-1.35, -1.2, -.05)), Vector((1.35, 1.2, 2.25)); LEVEL = .07


def cube(name, lo, hi):
    bpy.ops.mesh.primitive_cube_add(size=1); b = bpy.context.object; b.name = name; lo, hi = Vector(lo), Vector(hi); b.location = (lo + hi) / 2; b.scale = hi - lo
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); return b


def fluid(b, kind):
    m = b.modifiers.new("f", "FLUID"); m.fluid_type = kind; return {"DOMAIN": lambda: m.domain_settings, "FLOW": lambda: m.flow_settings, "EFFECTOR": lambda: m.effector_settings}[kind]()


dom = cube("domain", LO, HI); D = fluid(dom, "DOMAIN"); D.domain_type = "LIQUID"; D.resolution_max = o.res; D.use_adaptive_timesteps = True; D.timesteps_max = 6; D.cfl_condition = 3
D.time_scale = o.slow; D.use_mesh = True; D.mesh_scale = o.mesh; D.mesh_particle_radius = 1.7; D.mesh_smoothen_pos = 1; D.mesh_smoothen_neg = 1; D.flip_ratio = .97; D.particle_number = 2; D.particle_randomness = .1
D.use_diffusion = True; D.surface_tension = .02; D.viscosity_base = 1; D.viscosity_exponent = 6
D.cache_directory = cache; D.cache_frame_start, D.cache_frame_end = 1, o.frames; D.cache_type = "ALL"
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=.285, depth=1.6, location=(0, 0, .8)); E = fluid(bpy.context.object, "EFFECTOR"); E.effector_type = "COLLISION"; E.surface_distance = .5
pool = cube("pool", (LO.x, LO.y, LO.z), (HI.x, HI.y, LEVEL)); F = fluid(pool, "FLOW"); F.flow_type = "LIQUID"; F.flow_behavior = "GEOMETRY"
rng = random.Random(11); N = 14
for i in range(N):                                                             # a broken ring of water; tall at the back and sides, low in front of the label
    t = 2 * math.pi * (i + rng.uniform(-.25, .25)) / N; front = max(0, -math.sin(t)); side = abs(math.cos(t))
    r = .43 + rng.uniform(-.02, .03); up = (4.1 + 1.0 * (math.cos(t) < 0) * side + rng.uniform(-.9, .6)) * (1 - .62 * front) * o.up; out = 1.0 + .7 * side + rng.uniform(-.3, .3); turn = 1.3
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1, location=(r * math.cos(t), r * math.sin(t), .12)); b = bpy.context.object
    b.scale = (.055, .125, .15 + .05 * rng.random()); b.rotation_euler = (0, 0, t); F = fluid(b, "FLOW"); F.flow_type = "LIQUID"; F.flow_behavior = "GEOMETRY"
    F.use_initial_velocity = True; F.velocity_factor = 0; F.velocity_coord = (out * math.cos(t) - turn * math.sin(t), out * math.sin(t) + turn * math.cos(t), up)
bpy.context.view_layer.objects.active = dom; t = time.time(); bpy.ops.object.select_all(action="DESELECT"); dom.select_set(True); bpy.ops.fluid.bake_all(); size = sum(os.path.getsize(f"{r}/{n}") for r, _, names in os.walk(cache) for n in names); print(f"BAKE {time.time() - t:.0f}s, solver files {size / 1e6:.0f} MB", flush=True)
total = 0
for f in range(1, o.frames + 1):
    sc.frame_set(f); ob = dom.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ob.to_mesh(); me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3) + np.array(dom.location, np.float32); q = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", q); q = q.reshape(-1, 3)
    lo, hi = np.array(LO), np.array(HI); e = .05                                  # drop the walls and floor of the tank, keep the open surface
    edge = (np.abs(v[:, 0]) > hi[0] - e) | (np.abs(v[:, 1]) > hi[1] - e) | (v[:, 2] < lo[2] + .045); keep = ~edge[q].any(1); q = q[keep]
    used = np.unique(q); new = np.full(len(v), -1, np.int32); new[used] = np.arange(len(used)); v, q = v[used], new[q]
    np.savez_compressed(f"{o.out}/{f:04d}.npz", v=np.round((v - lo) / (hi - lo) * 65535).astype(np.uint16), f=q.astype(np.int32)); total += os.path.getsize(f"{o.out}/{f:04d}.npz")
    if f % 10 == 1: print(f"F {f} verts {len(v)} top {v[:, 2].max():.2f} wide {np.abs(v[v[:, 2] > .2][:, 0]).max() if (v[:, 2] > .2).any() else 0:.2f} rest {np.median(v[:, 2]):.3f} total {total / 1e6:.0f} MB", flush=True)
    ob.to_mesh_clear()
shutil.rmtree(cache, ignore_errors=True)
