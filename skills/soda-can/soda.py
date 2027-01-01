"""The SODA advert: one cold can of a drink that does not exist. One camera; each step adds one thing.

Stills:  blender -b --factory-startup -P soda.py -- --steps 0,1,6 --size 540x960 --samples 48 --out <dir> [--view words] [--time 3] [--save]
Moving:  blender -b --factory-startup -P soda.py -- --plan shots.json --out <dir> [--shots a,b]     (finished frames are kept)
Step 0 grey can · 1 shape and label · 2 metal · 3 cold drops · 4 light · 5 ice and splash · 6 camera and colour
One unit is 10 cm.
"""
import bpy, sys, os, math, random, argparse, time, json
import numpy as np
from mathutils import Matrix, Vector, noise

HOME = os.path.expanduser(os.environ.get("SODA_HOME", os.path.join(os.path.dirname(__file__), "assets")))
PI, FPS = math.pi, 24
R, TOP = .29, 1.447                                   # can radius and height: a slim 330 ml can
WATER = .07                                           # height of the water on the table
TEAL, TEAL_DEEP = (.0, .43, .50), (.0, .10, .16)
UNTIL = float(os.environ.get("SODA_UNTIL", "inf"))   # a long film is made in parts: no new frame after this time (seconds since 1970)
clocks = []                                           # functions f(t): each moves one thing
SPLASH_FROM, DROPS_FROM = [0.0], [0.0]                # clip seconds when the splash and the running drops start


def link(o, parent=None):
    bpy.context.scene.collection.objects.link(o); o.parent = parent; return o


def mesh(name, v, f, m, smooth=True, parent=None):
    me = bpy.data.meshes.new(name); fill(me, np.asarray(v, np.float32), np.asarray(f, np.int32) if not isinstance(f, list) else f)
    if smooth: me.shade_smooth()
    me.materials.append(m); return link(bpy.data.objects.new(name, me), parent)


def fill(me, v, f):
    if isinstance(f, list): me.from_pydata([tuple(p) for p in v], [], f); return
    n = f.shape[1]; me.vertices.add(len(v)); me.vertices.foreach_set("co", v.ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.ravel())
    me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, n, dtype=np.int32)); me.update(calc_edges=True)


# ---------- surfaces ----------
def mat(name, color=(.5, .5, .5), rough=.5, metal=0, coat=0, emit=None, strength=0):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*color, 1); b["Roughness"].default_value = rough; b["Metallic"].default_value = metal; b["Coat Weight"].default_value = coat; b["Coat Roughness"].default_value = .04
    if emit: b["Emission Color"].default_value = (*emit, 1); b["Emission Strength"].default_value = strength
    return m


def water(name="water", ior=1.333, tint=(1, 1, 1), rough=0, shadow=.86):
    """Clear water or ice. Shadow rays pass through, so a drop does not leave a black spot under it."""
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    g = N.new("ShaderNodeBsdfGlass"); g.inputs["IOR"].default_value = ior; g.inputs["Roughness"].default_value = rough; g.inputs["Color"].default_value = (*tint, 1)
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (shadow * tint[0], shadow * tint[1], shadow * tint[2], 1)
    lp = N.new("ShaderNodeLightPath"); mx = N.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; s = N.new("ShaderNodeMixShader"); o = N.new("ShaderNodeOutputMaterial")
    L.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); L.new(lp.outputs["Is Diffuse Ray"], mx.inputs[1]); L.new(mx.outputs[0], s.inputs[0]); L.new(g.outputs[0], s.inputs[1]); L.new(t.outputs[0], s.inputs[2]); L.new(s.outputs[0], o.inputs[0])
    return m


def can_skin(level):
    """Step 1: the label as flat print. Step 2: the coral ink turns see-through over bare aluminium; cream stays solid. Step 3: a cold bloom."""
    m = bpy.data.materials.new("skin"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"].inputs

    def img(f, data=False):
        n = N.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(f"{HOME}/label/{f}.png", check_existing=True); n.interpolation = "Cubic"
        if data: n.image.colorspace_settings.name = "Non-Color"
        return n
    c = img("label"); L.new(c.outputs[0], b["Base Color"])
    if level < 2: b["Roughness"].default_value = .75; b["Specular IOR Level"].default_value = .2; return m
    k = img("label_ink", True); mt = N.new("ShaderNodeMath"); mt.operation = "MULTIPLY"; mt.inputs[1].default_value = .93; L.new(k.outputs[0], mt.inputs[0]); metal = mt.outputs[0]
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (3, 3, 260); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1; n.inputs["Detail"].default_value = 3
    L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], n.inputs["Vector"])                # fine rings left by the drawing of the can
    if level == 4:                                                                                       # bare turquoise table: thicker ink at the foot, or the metal mirrors the table and turns purple
        sp = N.new("ShaderNodeSeparateXYZ"); f = N.new("ShaderNodeMapRange"); f.interpolation_type = "SMOOTHSTEP"; f.inputs["From Min"].default_value = .15; f.inputs["From Max"].default_value = .6; f.inputs["To Min"].default_value = .5
        cut = N.new("ShaderNodeMath"); cut.operation = "MULTIPLY"; L.new(tc.outputs["Object"], sp.inputs[0]); L.new(sp.outputs["Z"], f.inputs[0]); L.new(f.outputs[0], cut.inputs[0]); L.new(metal, cut.inputs[1]); metal = cut.outputs[0]
    L.new(metal, b["Metallic"])
    r = N.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = .13; r.inputs["To Max"].default_value = .24; L.new(n.outputs[0], r.inputs[0]); rough = r.outputs[0]
    b["Coat Weight"].default_value = 1; b["Coat Roughness"].default_value = .03; b["Coat IOR"].default_value = 1.7
    if level >= 3:                                                                                       # cold bloom: a mat grey breath in soft patches
        n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 5; n2.inputs["Detail"].default_value = 5; L.new(tc.outputs["Object"], n2.inputs["Vector"])
        q = N.new("ShaderNodeMapRange"); q.inputs["From Min"].default_value = .42; q.inputs["From Max"].default_value = .64; q.inputs["To Max"].default_value = .2; L.new(n2.outputs[0], q.inputs[0])
        ad = N.new("ShaderNodeMath"); L.new(rough, ad.inputs[0]); L.new(q.outputs[0], ad.inputs[1]); rough = ad.outputs[0]; L.new(q.outputs[0], b["Coat Roughness"])
    L.new(rough, b["Roughness"]); return m


# ---------- the can ----------
BODY = [(.235, 0), (.245, .004), (.252, .02), (.262, .05), (.279, .085), (.288, .115), (R, .15), (R, 1.255), (.289, 1.285), (.284, 1.315), (.274, 1.35), (.264, 1.378), (.259, 1.395), (.258, 1.405)]
LID = [(.258, 1.405), (.268, 1.412), (.2715, 1.42), (.2715, 1.436), (.269, 1.444), (.264, TOP), (.258, 1.4455), (.2545, 1.44), (.252, 1.425), (.247, 1.392), (.242, 1.383), (.236, 1.383), (.232, 1.391), (.229, 1.410), (.222, 1.416), (0, 1.416)]


def smooth(prof, step=.006):
    """Round the corners of a profile with a Catmull-Rom curve."""
    P = [Vector(p) for p in prof]; out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]; n = max(2, min(24, int((c - b).length / step)))
        if (c - b).length > .3: out += [b.lerp(c, j / n) for j in range(n)]; continue
        m0 = (c - a) * .5 * min(1, 2 * (c - b).length / max(1e-6, (b - a).length + (c - b).length)); m1 = (d - b) * .5 * min(1, 2 * (c - b).length / max(1e-6, (d - c).length + (c - b).length))
        for j in range(n):
            t = j / n; out.append(b * (2 * t**3 - 3 * t**2 + 1) + m0 * (t**3 - 2 * t**2 + t) + c * (3 * t**2 - 2 * t**3) + m1 * (t**3 - t**2))
    return out + [P[-1]]


def lathe(name, prof, m, parent, seg=160, uv=False):
    n = len(prof); v = [(r * math.cos(2 * PI * i / seg), r * math.sin(2 * PI * i / seg), z) for i in range(seg) for r, z in prof]
    f = np.array([(i * n + j, ((i + 1) % seg) * n + j, ((i + 1) % seg) * n + j + 1, i * n + j + 1) for i in range(seg) for j in range(n - 1)], np.int32); o = mesh(name, v, f, m, parent=parent)
    if uv:                                                                                               # u runs round the can, v is height; the front (towards -y) shows the first logo
        l = o.data.uv_layers.new(name="UVMap"); q = np.empty((len(f), 4, 2), np.float32); i = np.repeat(np.arange(seg), n - 1); j = np.tile(np.arange(n - 1), seg); z = np.array([p[1] for p in prof]) / 1.45
        for k, (di, dj) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): q[:, k, 0] = (i + di) / seg + .5; q[:, k, 1] = z[j + dj]
        l.data.foreach_set("uv", q.ravel())
    return o


def can(level):
    root = link(bpy.data.objects.new("can", None)); root.location.z = .012
    if level == 0:                                                                                       # the ugly one: sixteen flat sides, no lid, no print
        g = mat("clay", (.42, .42, .42), .9); lathe("grey", [Vector(p) for p in ((0, 0), (.29, 0), (.29, 1.33), (.25, 1.42), (0, 1.42))], g, root, seg=12).data.shade_flat()

        def turn(t): root.rotation_euler.z = math.radians(38) * t                                          # it turns, so the flat sides catch the light one after another
        clocks.append(turn); return root
    alu = mat("alu", (.82, .83, .85), .22, 1) if level >= 2 else mat("alu_flat", (.6, .6, .61), .8)
    lathe("body", smooth(BODY), can_skin(level) if level >= 1 else mat("blank", (.8, .8, .8), .6), root, uv=True)            # level .5: the real shape, no label yet
    lathe("lid", smooth(LID), alu, root)
    # the pull tab: a flat ring with a hole, a rivet, and the scored mouth
    c = bpy.data.curves.new("tab", "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"; c.extrude = .003; c.bevel_depth = .004; c.bevel_resolution = 3
    for rx, ry, y, back in ((.058, .1, -.03, False), (.034, .034, -.075, True)):
        s = c.splines.new("POLY"); s.points.add(39); s.use_cyclic_u = True
        for i, p in enumerate(s.points): t = 2 * PI * i / 40 * (-1 if back else 1); p.co = (rx * abs(math.cos(t)) ** .8 * math.copysign(1, math.cos(t)), y + ry * math.sin(t), 0, 1)
    c.materials.append(alu); o = link(bpy.data.objects.new("tab", c), root); o.location = (0, 0, 1.434); o.rotation_euler = (math.radians(-3), 0, math.radians(35))
    lathe("rivet", [Vector(p) for p in ((.018, 1.41), (.018, 1.441), (.014, 1.445), (0, 1.446))], alu, root, 32)

    def sway(t): root.rotation_euler.z = math.radians(9) * math.sin(2 * PI * t / 9 - .5)                # a slow turn, so light runs over the metal
    clocks.append(sway); return root


# ---------- cold drops ----------
def radius_at(z):
    for (r0, z0), (r1, z1) in zip(BODY, BODY[1:]):
        if z0 <= z <= z1: return r0 + (r1 - r0) * (z - z0) / max(1e-6, z1 - z0)
    return R


def cap(n=9, rings=4):
    """Unit drop: a low dome, slightly heavy at the foot. x along the can, y up the can, z out of the can."""
    v = [(0, 0, 1)]; f = []
    for j in range(1, rings + 1):
        a = PI / 2 * 1.08 * j / rings
        for i in range(n): t = 2 * PI * i / n; v.append((math.sin(a) * math.cos(t), math.sin(a) * math.sin(t), math.cos(a)))
    for i in range(n): f.append((0, 1 + i, 1 + (i + 1) % n))
    for j in range(rings - 1):
        a, b = 1 + j * n, 1 + (j + 1) * n
        for i in range(n): k = (i + 1) % n; f += [(a + i, b + i, b + k), (a + i, b + k, a + k)]
    return np.array(v, np.float32), np.array(f, np.int32)


def drops_mesh(D, rng, fine):
    """D: rows of angle, height, radius, stretch. One mesh for all of them, laid on the wall of the can."""
    v0, f0 = cap(*((14, 6) if fine else (7, 3))); V, F = [], []
    for k, (a, z, r, st) in enumerate(D):
        p = v0.copy(); w = 1 + .16 * np.sin(2 * np.arctan2(p[:, 1], p[:, 0]) + rng.uniform(0, 6)) + .09 * np.sin(3 * np.arctan2(p[:, 1], p[:, 0]) + rng.uniform(0, 6))
        x, y, h = p[:, 0] * w * r, p[:, 1] * w * r * st, p[:, 2] * r * rng.uniform(.42, .62); y -= .35 * h * (st > 1.05)
        ang = a + x / R; rad = np.array([radius_at(q) for q in np.clip(z + y, 0, 1.4)]) + h - .0006
        V.append(np.stack([rad * np.cos(ang), rad * np.sin(ang), z + y], 1)); F.append(f0 + k * len(v0))
    return np.concatenate(V), np.concatenate(F)


def drops(root):
    """Thousands of still drops, big ones first so small ones fill the gaps, plus runners that slide down and leave beads."""
    rng = random.Random(8); w = water(); G = {}; cell = .03
    runs = []                                                                                            # each runner: angle, start height, wobble, start time, speed
    for a, z, t0, sp in ((-2.03, 1.2, .2, .17), (-1.18, 1.05, .9, .13), (-1.72, .52, 1.5, .10), (-2.42, .95, 2.2, .16), (-.86, 1.22, 2.9, .15), (-1.42, .50, .0, .11), (-2.2, .66, 3.6, .14), (-1.0, .62, 4.2, .12), (-1.6, 1.28, .5, .19)):
        runs.append((a, z, rng.uniform(0, 6), t0, sp))
    along = lambda run, z: run[0] + .035 * math.sin(z * 11 + run[2]) + .016 * math.sin(z * 29 + run[2] * 2)

    def free(a, z, r):
        for run in runs:
            if z < run[1] + .01 and abs(a - along(run, z)) * R < r + .017: return False
        i, j = int(a * R / cell), int(z / cell); q = int(math.ceil((r + .05) / cell))
        for x in range(i - q, i + q + 1):
            for y in range(j - q, j + q + 1):
                for b, c, s in G.get((x, y), ()):
                    if ((a - b) * R) ** 2 + (z - c) ** 2 < ((r + s) * .93) ** 2: return False
        return True
    big, small = [], []
    for count, lo, hi in ((90, .017, .028), (520, .009, .017), (2600, .0045, .009), (9000, .0018, .0045)):
        for _ in range(count):
            a, z = rng.uniform(-PI, 0), rng.uniform(.09, 1.375); r = lo + (hi - lo) * rng.random() ** 1.8     # only the half the camera sees
            if noise.noise(Vector((a * 1.6, z * 3.1, lo * 50))) < -.32 or not free(a, z, r): continue
            G.setdefault((int(a * R / cell), int(z / cell)), []).append((a, z, r)); (big if r > .007 else small).append((a, z, r, 1 + rng.random() * (.35 if r > .012 else .08)))
    for n, D in (("drops_big", big), ("drops_small", small)): v, f = drops_mesh(D, rng, n == "drops_big"); mesh(n, v, f, w, parent=root)
    print("drops", len(big), len(small))
    # drops on the lid and rim
    v0, f0 = cap(12, 5); V, F = [], []
    for k in range(120):
        a = rng.uniform(-PI, PI); d = .222 * math.sqrt(rng.random()); r = rng.uniform(.004, .013); V.append(np.stack([d * math.cos(a) + v0[:, 0] * r, d * math.sin(a) + v0[:, 1] * r, 1.4155 + v0[:, 2] * r * .55], 1)); F.append(f0 + k * len(v0))
    mesh("drops_lid", np.concatenate(V), np.concatenate(F), w, parent=root)
    hv, hf = cap(18, 9); heads, beads = [], []
    for k, run in enumerate(runs):
        heads.append(mesh(f"runner{k}", hv, hf, w, parent=root)); z = run[1]; D = []
        while z > .12: z -= rng.uniform(.012, .045); D.append((along(run, z), z, rng.uniform(.0025, .0065), 1.15))
        beads.append([(z_, mesh(f"bead{k}", *drops_mesh([d], rng, True), w, parent=root)) for d in D for z_ in (d[1],)])

    def slide(t):
        t -= DROPS_FROM[0]
        for run, h, B in zip(runs, heads, beads):
            s = max(0, t - run[3]); go = run[4] * (s + .35 * math.sin(s * 2.1 + run[2]) - .35 * math.sin(run[2])); z = max(.1, run[1] - max(0, go)); a = along(run, z); r = .0165
            p = hv.copy(); y = p[:, 1] * r * 1.5; y = np.where(y > 0, y * 1.5, y); x = p[:, 0] * r * np.where(y > 0, np.clip(1 - y / (r * 3.2), .2, 1), 1); hh = p[:, 2] * r * .62 * np.where(y > 0, np.clip(1 - y / (r * 3), .2, 1), 1)
            zz = z + y; ang = np.array([along(run, q) for q in zz]) + x / R; rad = np.array([radius_at(q) for q in np.clip(zz, 0, 1.4)]) + hh - .0006
            h.data.vertices.foreach_set("co", np.stack([rad * np.cos(ang), rad * np.sin(ang), zz], 1).astype(np.float32).ravel()); h.data.update()
            for zb, b in B: b.hide_render = zb < z + .03
    clocks.append(slide)


# ---------- ice ----------
def ice_mat():
    if "ice" in bpy.data.materials: return bpy.data.materials["ice"]
    m = water("ice", 1.31, (.95, .99, 1), .015, .8); N, L = m.node_tree.nodes, m.node_tree.links; g = next(n for n in N if n.type == "BSDF_GLASS")
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 9; n.inputs["Detail"].default_value = 3; tc = N.new("ShaderNodeTexCoord"); b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = .22; b.inputs["Distance"].default_value = .02
    L.new(tc.outputs["Object"], n.inputs["Vector"]); L.new(n.outputs[0], b.inputs["Height"]); L.new(b.outputs[0], g.inputs["Normal"]); return m


def cloud_mat():
    """The white heart of an ice cube: cracks and trapped air, solid in the middle and gone near the skin."""
    if "cloud" in bpy.data.materials: return bpy.data.materials["cloud"]
    m = bpy.data.materials.new("cloud"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"].inputs; b["Base Color"].default_value = (.9, .97, 1, 1); b["Roughness"].default_value = .5
    tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 14; n.inputs["Detail"].default_value = 6; n.inputs["Distortion"].default_value = 1.2
    ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; r = N.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value = .02; r.inputs["From Max"].default_value = .1; r.inputs["To Min"].default_value = .5; r.inputs["To Max"].default_value = 0
    k = N.new("ShaderNodeMapRange"); k.inputs["From Min"].default_value = .48; k.inputs["From Max"].default_value = .68; mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"
    L.new(tc.outputs["Object"], n.inputs["Vector"]); L.new(tc.outputs["Object"], ln.inputs[0]); L.new(ln.outputs["Value"], r.inputs[0]); L.new(n.outputs[0], k.inputs[0]); L.new(r.outputs[0], mu.inputs[0]); L.new(k.outputs[0], mu.inputs[1]); L.new(mu.outputs[0], b["Alpha"]); return m


def ice_cube(loc, size, seed, rot):
    rng = random.Random(seed); n = 14; V, F, at = [], [], {}

    def vert(p):
        k = tuple(round(c * 1000) for c in p)
        if k not in at:
            q = Vector(p); l8 = (abs(q.x) ** 7 + abs(q.y) ** 7 + abs(q.z) ** 7) ** (1 / 7); q = q / l8                              # a cube with round corners
            q *= 1 + .07 * noise.noise(q * 1.3 + Vector((seed, 0, 0))) + .02 * noise.noise(q * 4 + Vector((0, seed, 0))); q.z *= .92; at[k] = len(V); V.append(q * size / 2)
        return at[k]
    for ax in range(3):
        for s in (-1, 1):
            for i in range(n):
                for j in range(n):
                    c = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [0, 0, 0]; p[ax] = s; p[(ax + 1) % 3] = -1 + 2 * (i + di) / n; p[(ax + 2) % 3] = -1 + 2 * (j + dj) / n; c.append(vert(p))
                    F.append(c if s > 0 else c[::-1])
    o = mesh("ice", V, np.array(F, np.int32), ice_mat()); o.location = loc; o.rotation_euler = rot
    for k in range(5):                                                                                                                # cracks: thin sheets through the middle
        s = size * .3; cv = [(x * s + rng.gauss(0, .004), y * s + rng.gauss(0, .004), .02 * size * math.sin(3 * x + k) + .02 * size * math.cos(2.5 * y)) for x in np.linspace(-1, 1, 7) for y in np.linspace(-1, 1, 7)]
        c = mesh("crack", cv, np.array([(i * 7 + j, i * 7 + 7 + j, i * 7 + 8 + j, i * 7 + j + 1) for i in range(6) for j in range(6)], np.int32), cloud_mat(), parent=o); c.rotation_euler = [rng.uniform(0, PI) for _ in range(3)]; c.visible_shadow = False
    return o


def ice():
    for loc, s, seed, rot in (((-.47, -.12, .115), .27, 1, (.1, .15, .5)), ((-.30, -.43, .10), .23, 2, (.3, -.1, 1.1)), ((.45, -.20, .115), .28, 3, (-.12, .2, -.4)), ((.18, -.50, .09), .21, 4, (.2, .35, .2)),
                              ((-.76, .10, .10), .25, 5, (.2, 0, .9)), ((.74, .08, .11), .26, 6, (0, -.25, .3)), ((.62, -.52, .085), .2, 7, (.5, .1, .8)), ((-.60, -.60, .085), .2, 8, (-.3, .2, .1)),
                              ((.40, .42, .12), .28, 9, (.1, .1, .7)), ((-.42, .40, .12), .28, 10, (.1, -.2, .2)), ((-.55, -.02, .335), .22, 11, (.7, .5, .3)), ((.56, -.06, .345), .21, 12, (.4, -.6, 1.0))):
        o = ice_cube(loc, s, seed, rot); base = Vector(loc)

        def bob(t, o=o, base=base, s=seed, r=rot): o.location = base + Vector((0, 0, .006 * math.sin(1.3 * t + s))); o.rotation_euler = (r[0] + .025 * math.sin(.9 * t + s), r[1] + .02 * math.cos(1.1 * t + s), r[2])
        clocks.append(bob)
    for k, (p0, v, spin, s) in enumerate((((-.50, -.05, .80), (-.03, 0, .035), (.35, .5, .2), .2), ((.55, .05, 1.0), (.028, 0, .03), (-.4, .3, -.3), .18))):   # two cubes in the air
        o = ice_cube(p0, s, 20 + k, (0, 0, 0)); p0, v = Vector(p0), Vector(v)

        def fly(t, o=o, p0=p0, v=v, w=spin, k=k): t = max(0, t - SPLASH_FROM[0]); o.location = p0 + v * t + Vector((0, 0, -.006 * t * t)); o.rotation_euler = [a * t + 1 + k for a in w]
        clocks.append(fly)


# ---------- splash ----------


def part(v):
    """Lower the water in front of the can, so the flavour line shows. The splash keeps its height at the sides and back."""
    ease = lambda k: (lambda c: c * c * (3 - 2 * c))(np.clip(k, 0, 1))
    w = ease((.46 - np.abs(v[:, 0])) / .16) * ease((-.08 - v[:, 1]) / .17); cap = .17 + .3 * np.clip(-v[:, 1] - .6, 0, None)
    v[:, 2] -= w * .9 * np.clip(v[:, 2] - cap, 0, None); return v


def splash():
    """The baked water, one mesh a frame, and the still water around the tank."""
    w = water(); files = sorted(f for f in os.listdir(f"{HOME}/splash") if f.endswith(".npz")); lo, hi = np.array((-1.35, -1.2, -.05)), np.array((1.35, 1.2, 2.25)); o = mesh("splash", [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)], w)

    def show(t):
        i = min(len(files) - 1, max(0, round((t - SPLASH_FROM[0]) * FPS)))
        if o.get("i") == i: return
        d = np.load(f"{HOME}/splash/{files[i]}"); me = bpy.data.meshes.new("splash"); fill(me, part((d["v"] / 65535 * (hi - lo) + lo).astype(np.float32)), d["f"]); me.shade_smooth(); me.materials.append(w); old = o.data; o.data = me; bpy.data.meshes.remove(old); o["i"] = i
    clocks.append(show); x, y, B = 1.3, 1.15, 14                                                         # flat water outside the tank, at the same level
    v = [(-x, -y, WATER), (x, -y, WATER), (x, y, WATER), (-x, y, WATER), (-B, -B, WATER), (B, -B, WATER), (B, B, WATER), (-B, B, WATER)]; mesh("pool", v, [(0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], w, smooth=False)


def spray():
    """Fine drops hanging in the air. They drift slowly, and the near ones go soft when the lens is on."""
    rng = random.Random(5); v0, f0 = [], []
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1); s = bpy.context.object; v0 = np.array([v.co for v in s.data.vertices], np.float32); f0 = np.array([p.vertices for p in s.data.polygons], np.int32); bpy.data.objects.remove(s)
    for k in range(5):
        V, F = [], []
        for i in range(110):
            a = rng.uniform(0, 2 * PI); d = rng.uniform(.38, 1.05); y = d * math.sin(a); z = .15 + 1.75 * rng.random() ** 1.5
            if y < 0 and abs(d * math.cos(a)) < .36: continue                                            # keep the label clear
            r = .0035 + .013 * rng.random() ** 4; V.append(v0 * r * np.array((1, 1, rng.uniform(.9, 1.35))) + np.array((d * math.cos(a), y, z))); F.append(f0 + (len(V) - 1) * len(v0))
        o = mesh("spray", np.concatenate(V).astype(np.float32), np.concatenate(F), water()); vel = Vector((rng.uniform(-.012, .012), 0, rng.uniform(.01, .045)))

        def drift(t, o=o, vel=vel): s = t - SPLASH_FROM[0]; k = 1 + .035 * s; o.location = vel * s - Vector((0, 0, .003 * s * s)); o.scale = (k, k, 1)
        clocks.append(drift)


# ---------- light ----------
def light(loc, color, watts, size, target, shape=None, glossy=True, camera=False):
    d = bpy.data.lights.new("L", "AREA"); d.color = color; d.energy = watts; d.size = size
    if shape: d.shape = "RECTANGLE"; d.size_y = shape
    o = link(bpy.data.objects.new("L", d)); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); o.visible_glossy = glossy; o.visible_camera = camera; o.visible_transmission = glossy; return o


def world(level):
    w = bpy.data.worlds.new("W"); bpy.context.scene.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; b = N["Background"]
    if level < 2: b.inputs[0].default_value = (.8, .8, .8, 1); b.inputs[1].default_value = .75; return
    e = N.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(f"{HOME}/dl/studio_small_08/studio.hdr", check_existing=True); mp = N.new("ShaderNodeMapping"); tc = N.new("ShaderNodeTexCoord"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(200))
    L.new(tc.outputs["Generated"], mp.inputs[0]); L.new(mp.outputs[0], e.inputs[0]); L.new(e.outputs[0], b.inputs[0]); b.inputs[1].default_value = 1.0 if level < 4 else .12


def studio(level):
    """A table that curves up into the wall behind. Grey until step 4."""
    if level < 4: m = mat("grey_set", (.36, .36, .36), .85)
    else:
        m = bpy.data.materials.new("teal_set"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"].inputs; b["Roughness"].default_value = .45; b["Specular IOR Level"].default_value = .3
        g = N.new("ShaderNodeNewGeometry"); d = N.new("ShaderNodeVectorMath"); d.operation = "DISTANCE"; d.inputs[1].default_value = (.15, 5.2, 1.55); r = N.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value = .1; r.inputs["From Max"].default_value = 3.3; r.interpolation_type = "SMOOTHSTEP"
        c = N.new("ShaderNodeMix"); c.data_type = "RGBA"; c.inputs[6].default_value = (.0, .40, .50, 1); c.inputs[7].default_value = (*TEAL_DEEP, 1); L.new(g.outputs["Position"], d.inputs[0]); L.new(d.outputs["Value"], r.inputs[0]); L.new(r.outputs[0], c.inputs[0]); L.new(c.outputs[2], b["Base Color"])
    P = [(-14, 0), (2.2, 0)] + [(2.2 + 3 * math.sin(a), 3 - 3 * math.cos(a)) for a in np.linspace(0, PI / 2, 24)[1:]] + [(5.2, 16)]
    v = [(x, y, z) for y, z in P for x in (-16, 16)]; mesh("set", v, np.array([(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(P) - 1)], np.int32), m)


def lights(level):
    if level < 2: light((-2, -4, 6), (1, 1, 1), 160, 6, (0, 0, .5)); return
    if level < 4: light((-3, -3, 3.0), (1, 1, 1), 150, 1.2, (0, 0, .8), 3); light((1.5, -5.2, 2.6), (1, 1, 1), 70, 1.5, (0, 0, .75), 2.6); return
    light((-2.5, -1.9, 1.7), (1, .97, .92), 260, .55, (0, 0, .75), 3.4)                                   # the one strong light: a tall soft box on the left
    light((2.3, .9, 1.5), (.75, .97, 1), 85, .35, (0, 0, .8), 3.0)                                       # its bounce: a thin cool edge on the right
    light((0, 1.7, 4.4), (.85, 1, 1), 150, 1.4, (0, -.2, .3))                                              # from behind and above, so water and ice light up
    light((1.5, -5.2, 2.6), (1, .98, .95), 95, 1.5, (0, 0, .75), 2.6)                                     # a wide, weak card near the camera: fills the middle of the metal
    light((-.2, -3.0, .12), (1, .5, .34), 45, .9, (0, 0, .16), .25)                        # a low warm strip: the foot of the can stays pink, not purple
    light((.1, 3.0, 1.2), (.25, 1, 1), 85, 1.2, (.15, 5.2, 1.55), glossy=False)                       # a glow on the wall behind the can


# ---------- camera and picture ----------
VIEWS = {"full": dict(shift=.045, lens=76), "words": dict(shift=-.025, lens=53),   # room above the lid for the title
         "steps": dict(shift=-.103, lens=46.5)}                                                              # room above for a title and a line, below for a caption and a prompt
EYE, AIM = Vector((.0, -5.5, 2.0)), Vector((0, 0, .78))


def camera(level, view):
    c = bpy.data.cameras.new("Cam"); o = link(bpy.data.objects.new("Cam", c)); bpy.context.scene.camera = o; V = VIEWS[view]; c.sensor_fit = "VERTICAL"; c.sensor_height = 36; c.lens = V["lens"]; c.shift_y = V["shift"]
    if level >= 6: c.dof.use_dof = True; c.dof.aperture_fstop = .42 * (V["lens"] / 76) ** 2; c.dof.aperture_blades = 0
    push(o, 0); return o


def push(cam, k):
    """Move the camera towards the can: 0 is the start, 1 is one unit nearer."""
    cam.location = EYE + (AIM - EYE).normalized() * k; cam.rotation_euler = (AIM - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.dof.focus_distance = (AIM - cam.location).length - R


def picture(level, size, samples):
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; device = os.environ.get("SODA_DEVICE", "CPU").upper()
    if device != "CPU":
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = device
        p.get_devices()
        if not any(d.type == device for d in p.devices):
            raise RuntimeError(f"Cycles backend {device} has no compatible device")
        for d in p.devices:
            d.use = d.type == device
    cy = sc.cycles; cy.device = "CPU" if device == "CPU" else "GPU"; cy.samples = samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .02; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"; cy.seed = 4
    cy.max_bounces = 12; cy.transmission_bounces = 10; cy.glossy_bounces = 5; cy.diffuse_bounces = 3; cy.transparent_max_bounces = 16; cy.sample_clamp_indirect = 5; cy.caustics_reflective = cy.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast" if level >= 4 else "AgX - Base Contrast"; sc.view_settings.exposure = .35 if level >= 4 else 0
    if level < 4: return
    ng = bpy.data.node_groups.new("Comp", "CompositorNodeTree"); sc.compositing_node_group = ng; ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); N, L = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers"); out = N.new("NodeGroupOutput"); g = N.new("CompositorNodeGlare")
    for k, v in (("Type", "Bloom"), ("Threshold", 1.4), ("Strength", .22), ("Size", .5), ("Smoothness", .3)): g.inputs[k].default_value = v
    hs = N.new("CompositorNodeHueSat"); hs.inputs["Saturation"].default_value = 1.14; L.new(rl.outputs["Image"], g.inputs["Image"]); L.new(g.outputs["Image"], hs.inputs["Image"]); L.new(hs.outputs["Image"], out.inputs[0])


def paper(colour):
    """Steps 0 to 3 in front of plain coloured paper, in flat poster colours: bright, but still clearly not a studio."""
    bpy.data.materials["grey_set"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*map(float, colour.split(",")), 1)
    v = bpy.context.scene.view_settings; v.view_transform, v.look, v.exposure = "Standard", "None", .2


def build(level, view="full"):
    bpy.ops.wm.read_factory_settings(use_empty=True); clocks.clear(); world(level); studio(level); lights(level); cam = camera(level, view); root = can(level)
    if level >= 3: drops(root)
    if level >= 5: ice(); splash(); spray()
    return cam


def tick(t):
    for f in clocks: f(t)


def film(plan, out, only=None):
    """plan: {"size", "fps", "samples", "shots": [{"name", "level", "view", "frames", "t0", "push": [from, to], "splash_from"}]}. A frame already on disk is skipped, so a stopped run goes on."""
    P = json.load(open(plan)); fps = P["fps"]
    for sh in P["shots"]:
        d = f"{out}/{sh['name']}"; n = sh["frames"]; todo = [i for i in range(n) if not os.path.exists(f"{d}/{i:04d}.png")]
        if not todo or only and sh["name"] not in only: continue
        os.makedirs(d, exist_ok=True); t = time.time(); SPLASH_FROM[0] = sh.get("splash_from", 0); DROPS_FROM[0] = sh.get("drops_from", 0); cam = build(sh["level"], sh.get("view", "full")); picture(sh["level"], P["size"], P["samples"]); sc = bpy.context.scene; sc.render.use_persistent_data = True; a, b = sh["push"]; print(f"SHOT {sh['name']} build {time.time() - t:.1f}s", flush=True)
        for i in todo:
            if time.time() > UNTIL: print("TIME IS UP", flush=True); return
            tick(sh.get("t0", 0) + i / fps); push(cam, a + (b - a) * i / max(1, n - 1)); sc.render.filepath = f"{d}/part.png"; q = time.time(); bpy.ops.render.render(write_still=True); os.replace(f"{d}/part.png", f"{d}/{i:04d}.png")
            print(f"FRAME {sh['name']} {i + 1}/{n} {time.time() - q:.1f}s", flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--steps", default="6"); a.add_argument("--size", default="540x960"); a.add_argument("--samples", type=int, default=48); a.add_argument("--out", required=True); a.add_argument("--view", default="full", choices=tuple(VIEWS)); a.add_argument("--tag", default="")
    a.add_argument("--push", type=float, default=0); a.add_argument("--time", type=float, default=5, help="seconds; the splash is at its best near 5"); a.add_argument("--save", action="store_true"); a.add_argument("--plan"); a.add_argument("--shots"); a.add_argument("--paper", help="steps 0 to 3 in front of coloured paper instead of grey, as red,green,blue from 0 to 1")
    o = a.parse_args(sys.argv[sys.argv.index("--") + 1:]); size = tuple(map(int, o.size.split("x"))); os.makedirs(o.out, exist_ok=True)
    for lv in [] if o.plan else map(int, o.steps.split(",")):
        t = time.time(); cam = build(lv, o.view); picture(lv, size, o.samples); o.paper and lv < 4 and paper(o.paper); tick(o.time); push(cam, o.push); bpy.context.scene.render.filepath = f"{o.out}/step{lv}{dict(full='', words='w', steps='s')[o.view]}{o.tag}.png"
        if o.save: bpy.ops.wm.save_as_mainfile(filepath=f"{o.out}/step{lv}{o.tag}.blend")
        b = time.time(); bpy.ops.render.render(write_still=True); print(f"DONE step {lv} build {b - t:.1f}s render {time.time() - b:.1f}s", flush=True)
    if o.plan: film(o.plan, o.out, o.shots and o.shots.split(","))
