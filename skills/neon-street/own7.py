"""The seven "your own scene" prompts, each run once, in order, on a small scene that is not the street: a storm lantern on a workbench.
  blender -b --factory-startup -P own7.py -- --out <dir> [--steps 1,2,3] [--samples 96] [--wet wall]
Step n does what prompt n asks and keeps everything before it. Real sizes in metres are in SIZES."""
import bpy, sys, os, math, random, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
import kit
from kit import mat, tex, box, tube, light, flush, link

a = argparse.ArgumentParser(); a.add_argument("--out", required=True); a.add_argument("--steps", default="1,2,3,4,5,6,7"); a.add_argument("--samples", type=int, default=96); a.add_argument("--wet", choices=("bench", "wall"), default="bench"); a = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
SIZES = {"lantern": "0.16 wide, 0.30 high", "bench": "1.40 x 0.75, top at 0.75", "nearest wall": "0.25 behind the bench, 2.6 high", "window": "0.50 x 0.80", "tin": "0.075 wide, 0.11 high"}
WARM, BLUE, FLAME = (1, .56, .22), (.16, .34, 1), (1, .30, .05); TOP = .75; WALL = .60; BULB = (-.27, .34, 1.34)


def lathe(name, prof, m, z=0., x=0., y=0., n=64):
    v, f, k = [], [], len(prof)
    for i in range(n):
        c, s = math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n); v += [(x + r * c, y + r * s, z + h) for r, h in prof]
    for i in range(n):
        for j in range(k - 1): p, q = i * k + j, (i + 1) % n * k + j; f.append((p, q, q + 1, p + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.materials.append(m); [setattr(p, "use_smooth", True) for p in me.polygons]
    o = link(bpy.data.objects.new(name, me)); b = o.modifiers.new("b", "BEVEL"); b.width = .0015; b.segments = 2; b.limit_method = "ANGLE"; return o


def worn(m, edge=(.55, .5, .45), width=.006):
    """Small wear near edges: the bevel normal differs from the real one only close to an edge."""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]; bv, g, d, r, no, mx = (N.new("ShaderNode" + k) for k in ("Bevel", "NewGeometry", "VectorMath", "MapRange", "TexNoise", "Mix"))
    bv.inputs["Radius"].default_value = width; d.operation = "DOT_PRODUCT"; L.new(bv.outputs[0], d.inputs[0]); L.new(g.outputs["True Normal"], d.inputs[1]); no.inputs["Scale"].default_value = 40; L.new(d.outputs["Value"], r.inputs[0])
    r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .995, .90, 0, 1; mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; L.new(r.outputs[0], mu.inputs[0]); L.new(no.outputs[0], mu.inputs[1])
    mx.data_type = "RGBA"; mx.inputs[7].default_value = (*edge, 1); old = b.inputs["Base Color"].links; L.new(mu.outputs[0], mx.inputs[0])
    if old: L.new(old[0].from_socket, mx.inputs[6])
    else: mx.inputs[6].default_value = b.inputs["Base Color"].default_value
    L.new(mx.outputs[2], b.inputs["Base Color"]); return m


def patchy(m, scale=5., seed=0.):
    """Water that was spilled and half dried: mirror inside the patches, dull outside."""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]; g, no, r = (N.new("ShaderNode" + k) for k in ("NewGeometry", "TexNoise", "MapRange")); v = N.new("ShaderNodeVectorMath"); v.inputs[1].default_value = (seed, seed, 0); L.new(g.outputs["Position"], v.inputs[0]); L.new(v.outputs[0], no.inputs["Vector"])
    no.inputs["Scale"].default_value = scale; no.inputs["Detail"].default_value = 3; r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .515, .530, 0, 1; L.new(no.outputs[0], r.inputs[0])
    for name, wet in (("Roughness", .03), ("Coat Weight", 1.)):
        mx = N.new("ShaderNodeMix"); s = b.inputs[name]; L.new(r.outputs[0], mx.inputs[0]); mx.inputs[3].default_value = wet
        if s.links: L.new(s.links[0].from_socket, mx.inputs[2])
        else: mx.inputs[2].default_value = s.default_value
        L.new(mx.outputs[0], s)
    n = b.inputs["Normal"]                                              # still water is flat
    if n.links: mx = N.new("ShaderNodeMix"); mx.data_type = "VECTOR"; L.new(r.outputs[0], mx.inputs[0]); L.new(n.links[0].from_socket, mx.inputs[4]); L.new(g.outputs["Normal"], mx.inputs[5]); L.new(mx.outputs[1], n)
    return m


def lantern(k):
    P = (0, 0, TOP)
    if k < 3: box(mat("grey", (.5, .5, .5), .8), (0, 0, TOP + .15), (.16, .16, .30)); return
    rubber, steel = mat("rubber", (.012, .012, .012), .85), mat("steel", (.62, .60, .56), .28, 1); paint = worn(mat("paint", (.42, .018, .012), .32, 0, coat=.6), (.30, .27, .24), .004); glass = mat("glass", (1, 1, 1), .02, trans=1)
    lathe("foot", [(0, 0), (.080, 0), (.082, .006), (.080, .014), (0, .014)], rubber, TOP); lathe("tank", [(0, .014), (.078, .014), (.080, .022), (.080, .055), (.072, .070), (.050, .078), (0, .078)], paint, TOP)
    lathe("collar", [(0, .076), (.052, .076), (.054, .082), (.050, .090), (.050, .100), (.044, .106), (0, .106)], steel, TOP); lathe("knob", [(0, -.008), (.011, -.008), (.011, .008), (0, .008)], steel, TOP + .092, .064)
    lathe("globe", [(.040, .102), (.050, .118), (.056, .140), (.054, .165), (.044, .190), (.038, .204), (.0365, .204), (.0425, .190), (.0525, .165), (.0545, .140), (.0485, .118), (.0385, .102)], glass, TOP).visible_shadow = k < 5                                                        # clear glass must not block the light of the flame inside it
    lathe("cap", [(0, .202), (.046, .202), (.050, .208), (.046, .214), (.034, .220), (.030, .236), (.036, .240), (.030, .252), (0, .256)], paint, TOP)
    for s in (-1, 1): tube("side", [(s * .062, 0, TOP + .066), (s * .070, 0, TOP + .10), (s * .070, 0, TOP + .19), (s * .046, 0, TOP + .222)], .0045, steel)
    tube("wire", [(.066 * math.cos(t), .03 * math.sin(t), TOP + .222 + .078 * math.sin(t)) for t in [math.pi * i / 24 for i in range(25)]], .0018, steel); tube("wick", [(0, 0, TOP + .104), (0, 0, TOP + .118)], .005, rubber)
    f = lathe("flame", [(0, .114), (.007, .120), (.010, .131), (.007, .148), (.002, .166), (0, .172)], mat("flame", (0, 0, 0), .5, emit=(1, .42, .09), strength=26), TOP)
    if k < 5: f.visible_diffuse = False; f.data.materials[0].cycles.emission_sampling = "NONE"        # it glows, but nothing near it knows


def build(k, samples):
    kit.reset(); random.seed(3); sc = bpy.context.scene; grey = mat("grey", (.5, .5, .5), .8)
    if k < 4: wall = low = bench = legs = frame = tin = floor = grey
    else:
        wall = tex("wall", "peeling_painted_wall", .55, (.95, .9, .78), grime=.7); low = tex("low", "long_white_tiles", 1.1, (.55, .72, .66), .7, grime=.7); bench = worn(tex("bench", "rusty_painted_metal", .9, (.85, .95, 1.0), 1.1 if k < 6 else .55, grime=.1)); legs = worn(tex("legs", "rusty_painted_metal", .7, grime=.6))
        frame = worn(tex("frame", "worn_shutter", 1.2, (.8, .75, .65), grime=.5)); tin = worn(tex("tin", "painted_metal_shutter", 3, (.4, .7, .9), .7, grime=.2)); floor = tex("floor", "pavement_02", .6, (.7, .7, .7), grime=.6)
    if k >= 6: patchy(bench if a.wet == "bench" else wall, 6.5 if a.wet == "bench" else 3, 1.7)
    box(bench, (0, -.02, TOP - .02), (1.40, .75, .04), group="bench"); [box(legs, (x, y, .355), (.05, .05, .71)) for x in (-.65, .65) for y in (-.34, .30)]; box(floor, (0, -1.5, -.05), (5, 6, .1))
    X, W, Z, H = .25, .50, 1.05, .80                                    # the window: middle, width, bottom, height
    box(low, (0, WALL + .05, .52), (5, .12, 1.04)); box(wall, (X - W / 2 - 1.2, WALL + .06, 1.82), (2.4, .12, 1.56)); box(wall, (X + W / 2 + 1.2, WALL + .06, 1.82), (2.4, .12, 1.56)); box(wall, (X, WALL + .06, 2.23), (W, .12, .76))
    for c, s in (((X, WALL + .02, Z), (W + .06, .10, .04)), ((X - W / 2, WALL + .03, Z + H / 2), (.04, .07, H)), ((X, WALL + .05, Z + H / 2), (.025, .03, H)), ((X, WALL + .05, Z + .30), (W, .03, .025))): box(frame, c, s)
    box(grey, (*BULB[:2], 1.42), (.045, .045, .06)) if k < 3 else tube("cord", [(BULB[0], BULB[1], 2.6), (BULB[0], BULB[1], 1.40)], .004, mat("cord", (.02, .02, .02), .7)); box(tin, (-.17, .17, TOP + .055), (.075, .075, .11)); lantern(k); flush(bevel=.003)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]
    if k == 1: bg.inputs[0].default_value, bg.inputs[1].default_value = (.8, .85, .9, 1), .9; light("AREA", (-1.5, -2, 2.6), (1, 1, 1), 60, 1.5, target=(0, 0, .8))
    else:
        bg.inputs[0].default_value, bg.inputs[1].default_value = (*BLUE, 1), .012; sky = mat("sky", (0, 0, 0), 1, emit=(.05, .12, .42), strength=1.4); box(sky, (X, WALL + .7, 1.6), (4, .02, 3)); flush()
        light("AREA", (X, WALL + .16, Z + H / 2), BLUE, 9, .5, target=(X - .3, -.6, TOP)); light("POINT", (BULB[0], BULB[1], BULB[2] - .02), WARM, 7, .025)      # weaker: the window. main: the bulb
        lathe("bulb", [(0, -.035), (.018, -.030), (.028, -.012), (.026, .010), (.014, .030), (.013, .050), (0, .050)], mat("bulb", (0, 0, 0), .5, emit=WARM, strength=9), BULB[2], *BULB[:2]).visible_shadow = False
    if k >= 5: light("POINT", (0, 0, TOP + .143), FLAME, 7, .012); light("AREA", (X, WALL - .02, Z + .3), BLUE, 1.2, .4, target=(X, 0, TOP))                    # the flame lights bench, tin and wall; the window lights its own sill
    if k >= 7:
        m = bpy.data.materials.new("air"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); v = N.new("ShaderNodeVolumeScatter"); v.inputs["Density"].default_value = .16; v.inputs["Anisotropy"].default_value = .3; L.new(v.outputs[0], N["Material Output"].inputs["Volume"])
        me = bpy.data.meshes.new("air"); bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -.75, 1.3)); o = bpy.context.object; o.scale = (4, 2.68, 2.5); o.data.materials.append(m); dust = mat("dust", (.8, .75, .7), .9)
        for _ in range(150): p = Vector((random.uniform(-.4, .4), random.uniform(-.7, .5), random.uniform(.8, 1.5))); r = random.uniform(.0005, .0011); box(dust, p, (r, r, r))
        flush()
    cam = bpy.data.cameras.new("c"); o = link(bpy.data.objects.new("c", cam)); o.location = (-.10, -1.22, 1.10); at = Vector((0, .06, .93)); o.rotation_euler = (at - o.location).to_track_quat("-Z", "Y").to_euler(); cam.lens = 46; cam.clip_start = .02; sc.camera = o
    if k >= 7: cam.dof.use_dof = True; cam.dof.focus_distance = (Vector((0, -.05, .87)) - o.location).length; cam.dof.aperture_fstop = 2.0
    r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = 540, 960; c = sc.cycles; c.samples = samples; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; c.max_bounces = 8; c.sample_clamp_indirect = 5
    device = os.environ.get("NEON_DEVICE", "CPU").upper()
    c.device = "CPU"
    if device != "CPU":
        preferences = bpy.context.preferences.addons["cycles"].preferences
        preferences.compute_device_type = device
        preferences.get_devices()
        if not any(candidate.type == device for candidate in preferences.devices):
            raise RuntimeError(f"Cycles backend {device} has no compatible device")
        for candidate in preferences.devices:
            candidate.use = candidate.type == device
        c.device = "GPU"
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Base Contrast" if k == 1 else "AgX - Punchy"; sc.view_settings.exposure = 0 if k == 1 else .5


os.makedirs(a.out, exist_ok=True)
if "1" in a.steps: print("SIZES", SIZES)
for k in map(int, a.steps.split(",")):
    t = time.time(); build(k, a.samples); bpy.context.scene.render.filepath = f"{a.out}/own{k}{'' if a.wet == 'bench' else '-' + a.wet}.png"; bpy.ops.render.render(write_still=True); print(f"own {k}: {time.time() - t:.1f} s", flush=True)
