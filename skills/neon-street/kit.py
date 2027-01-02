"""Small building kit for the NEON street: boxes, tubes, text and materials. Runs inside Blender 5.2."""
import bpy, math, os, random
from mathutils import Matrix, Vector

HOME = os.path.expanduser(os.environ.get("NEON_HOME", os.path.join(os.path.dirname(__file__), "assets")))
TEX, FONTS = f"{HOME}/dl/tex", f"{HOME}/fonts"
_mats, _fonts, _batches = {}, {}, {}
clocks = []         # functions f(t, frame): each moves one thing; tick() runs them all


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear(); _fonts.clear(); _batches.clear(); clocks.clear()


def tick(t, frame):
    for f in clocks: f(t, frame)


def link(o, parent=None):
    bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    return o


def _sock(n, *names):
    for k in names:
        if k in n.inputs: return n.inputs[k]
    raise KeyError(names)


def mat(name, color=(.5, .5, .5), rough=.5, metal=0, emit=None, strength=0, coat=0, trans=0, alpha=1, spec=None):
    """Plain surface. Same name returns the same material."""
    if name in _mats: return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .03
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["Alpha"].default_value = alpha
    if spec is not None: b.inputs["Specular IOR Level"].default_value = spec
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    m.diffuse_color = (*color, 1)
    _mats[name] = m
    return m


def tex(name, folder, scale=.33, tint=(1, 1, 1), rough_mul=1.0, bump=1.0, sat=1.0, grime=.5):
    """Photo-scanned surface (Poly Haven, CC0). UVs are in metres."""
    if name in _mats: return _mats[name]
    m = mat(name); nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    uv = N.new("ShaderNodeUVMap"); mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale,) * 3
    L.new(uv.outputs[0], mp.inputs[0])

    def img(kind, data):
        n = N.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(f"{TEX}/{folder}/{kind}.jpg", check_existing=True)
        if data: n.image.colorspace_settings.name = "Non-Color"
        L.new(mp.outputs[0], n.inputs[0]); return n
    d = img("diff", False)
    hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = sat
    L.new(d.outputs[0], hs.inputs["Color"])
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1; mul.inputs[7].default_value = (*tint, 1)
    L.new(hs.outputs[0], mul.inputs[6])
    # dirt that runs down the wall
    geo = N.new("ShaderNodeNewGeometry"); st = N.new("ShaderNodeMapping")
    st.inputs["Scale"].default_value = (2.2, 2.2, .22)
    ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 1.4; ns.inputs["Detail"].default_value = 6
    rp = N.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = .38; rp.color_ramp.elements[0].color = (1 - grime,) * 3 + (1,)
    rp.color_ramp.elements[1].position = .62
    L.new(geo.outputs["Position"], st.inputs[0]); L.new(st.outputs[0], ns.inputs["Vector"]); L.new(ns.outputs[0], rp.inputs[0])
    g = N.new("ShaderNodeMix"); g.data_type = "RGBA"; g.blend_type = "MULTIPLY"; g.inputs[0].default_value = 1
    L.new(mul.outputs[2], g.inputs[6]); L.new(rp.outputs[0], g.inputs[7])
    L.new(g.outputs[2], b.inputs["Base Color"])
    r = img("rough", True); rm = N.new("ShaderNodeMath"); rm.operation = "MULTIPLY"; rm.inputs[1].default_value = rough_mul
    L.new(r.outputs[0], rm.inputs[0]); L.new(rm.outputs[0], b.inputs["Roughness"])
    nn = img("nor_gl", True); nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = bump
    L.new(nn.outputs[0], nm.inputs["Color"]); L.new(nm.outputs[0], b.inputs["Normal"])
    return m


_F = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


def box(m, c, s, rot=None, group="street"):
    """Add a box (centre, size) to the batch for this material. Call flush() once at the end."""
    b = _batches.setdefault((group, m.name), ([], [], [], m))
    k = len(b[0]); x, y, z = (v / 2 for v in s)
    P = [Vector(p) for p in ((-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z))]
    R = rot.to_3x3() if rot else None; C = Vector(c)
    W = [(R @ p if R else p) + C for p in P]
    b[0].extend(W)
    for i, f in enumerate(_F):
        b[1].append(tuple(k + j for j in f))
        for j in f:
            p = P[j] + C
            b[2].append((p.x, p.y) if i < 2 else ((p.x, p.z) if i in (2, 4) else (p.y, p.z)))


def flush(parent=None, bevel=0.0):
    for (g, n), (v, f, uv, m) in list(_batches.items()):
        me = bpy.data.meshes.new(f"{g}_{n}"); me.from_pydata(v, [], f)
        l = me.uv_layers.new(name="UVMap"); l.data.foreach_set("uv", [c for p in uv for c in p])
        me.materials.append(m)
        o = link(bpy.data.objects.new(f"{g}_{n}", me), parent)
        if bevel:
            md = o.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 2
    _batches.clear()


def tube(name, pts, r, m, closed=False, parent=None, res=3, poly=True):
    c = bpy.data.curves.new(name, "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = res; c.use_fill_caps = True
    s = c.splines.new("POLY"); s.points.add(len(pts) - 1)
    for p, q in zip(s.points, pts): p.co = (*q, 1)
    s.use_cyclic_u = closed
    c.materials.append(m)
    return link(bpy.data.objects.new(name, c), parent)


def sag(a, b, drop, n=14):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / n) - Vector((0, 0, drop * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


def text(body, font, size, m, loc, rot=(math.pi / 2, 0, 0), extrude=0.0, outline=0.0, spacing=1.0, line=1.0, parent=None, res=4):
    """Filled sign letters, or glass-tube letters when outline (tube radius) is set."""
    if font not in _fonts: _fonts[font] = bpy.data.fonts.load(f"{FONTS}/{font}.ttf")
    c = bpy.data.curves.new("txt", "FONT"); c.body = body; c.font = _fonts[font]; c.size = size
    c.align_x = "CENTER"; c.align_y = "CENTER"; c.space_line = line; c.space_character = spacing; c.resolution_u = res
    if outline: c.fill_mode = "NONE"; c.bevel_depth = outline; c.bevel_resolution = 2
    else: c.extrude = extrude
    c.materials.append(m)
    o = link(bpy.data.objects.new("txt_" + body.replace("\n", ""), c), parent)
    o.location = loc; o.rotation_euler = rot
    return o


def light(kind, loc, color, watts, size=.5, rot=None, target=None, spot=1.0, blend=.6, ride=False):
    d = bpy.data.lights.new("L", kind); d.color = color; d.energy = watts
    if kind == "AREA": d.size = size
    elif kind in ("POINT", "SPOT"): d.shadow_soft_size = size
    if kind == "SPOT": d.spot_size = spot; d.spot_blend = blend
    o = link(bpy.data.objects.new("L", d)); o.location = loc
    if ride: o["ride"] = 1                                          # travels with a driving taxi
    if target is not None: o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    elif rot: o.rotation_euler = rot
    return o
