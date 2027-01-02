"""The NEON street. One camera; each step adds one thing.

Stills:  blender -b --factory-startup -P street.py -- --steps 0,1,6 --size 540x960 --samples 48 --out <dir> [--view words|taxi] [--push 1 --time .5] [--tag x] [--save] [--without 5]
Moving:  blender -b --factory-startup -P street.py -- --plan shots.json --out <dir> [--shots a,b]     (finished frames are kept)
Step 0 grey boxes · 1 night · 2 taxi · 3 old buildings · 4 neon · 5 wet road · 6 rain and lens
"""
import bpy, bmesh, sys, os, math, random, argparse, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector
import kit
from kit import mat, tex, box, tube, sag, text, light, flush, link

PI = math.pi
WALL = 4.7          # wall faces at x = +-WALL
KERB = 3.15
TAXI = (0.40, 0.2, -math.radians(66))  # x, y, heading

PINK, RED, GREEN, CYAN, AMBER, ICE, WHITE = (1, .05, .32), (1, .035, .02), (.05, 1, .28), (.03, .75, 1), (1, .36, .03), (.12, .34, 1), (1, .82, .6)
RAW = 1 / 4.695               # a Tripo file is one metre long; the real taxi is 4.695 m
SKY_RAIN = .07                # how solid a rain streak is at the top of the picture; .28 over the street
HEAD = math.radians(11.5)     # the camera looks a little to the right of the road


# ---------- step 0: grey boxes ----------
# ---------- a taxi that drives ----------
DRIVE = {}              # speed: metres per second, start: metres already driven. Empty: the taxi stands still, as in cuts 3 to 5
CAM = [-1.55, -7.9, 1.32]
STILL = (TAXI, tuple(CAM), HEAD)
LANE = ((.95, .2, -math.radians(87)), (-1.75, -7.7, 1.32), math.radians(13))    # taxi in the left lane, camera ahead of it on the other side
back = lambda: 110 if DRIVE else 0                                              # metres of extra street behind the camera
tiles = lambda y, step: [y - step * k for k in (range(3 if step > 40 else 4) if DRIVE else (0,))]   # the street goes on behind the camera


def drive(speed, start):
    """speed None: the old parked shot. Otherwise the taxi, its lights, the camera and the rain ride on one frame down a longer street."""
    global TAXI, HEAD
    DRIVE.clear(); TAXI, CAM[:], HEAD = STILL if speed is None else LANE
    if speed is not None: DRIVE.update(speed=speed, start=start)


def ride():
    """Hang everything that travels on one frame. Call after flush() and rain()."""
    rig = link(bpy.data.objects.new("rig", None))
    for o in list(bpy.context.scene.collection.objects):
        if o is not rig and o.parent is None and (o.get("ride") or o.type == "CAMERA" or o.name.split(".")[0] in ("taxi", "rain", "splash", "ride_clay")): o.parent = rig
    wheels = [(o, o["wheel"]) for o in bpy.data.objects if "wheel" in o]

    def go(t, frame):
        d = DRIVE["start"] + DRIVE["speed"] * t; rig.location.y = -d
        for o, radius in wheels: o.rotation_euler.y = d / radius
    kit.clocks.append(go)


def grey_scene(level=0):
    g = mat("clay", (.55, .55, .55), .8)
    b = back(); m = 18 - b / 2
    if level < 2: box(g, (0, m, -.05), (40, 70 + b, .1))
    for s in (-1, 1):
        for y in tiles(-8, 51):
            for w, h in ((8, 14), (7, 18), (9, 15), (8, 21), (10, 17), (9, 20)):
                box(g, (s * (WALL + 3), y + w / 2, h / 2), (6, w - .15, h)); y += w
        if level < 2: box(g, (s * (KERB + .75), m, .07), (1.5, 60 + b, .14))
    box(g, (0, 47, 12), (24, 4, 24))


def grey_taxi(k=1):
    """k: size. 1 is the real car, RAW is the size a Tripo file comes in."""
    g = mat("clay", (.55, .55, .55), .8); x, y, a = TAXI
    R = Matrix.Rotation(a, 4, "Z"); part = lambda px, pz, *d: box(g, R @ Vector((px, 0, pz)) * k + Vector((x, y, 0)), [v * k for v in d], R, "ride" if DRIVE else "street")
    part(0, .62, 4.6, 1.7, .7); part(-.3, 1.2, 2.3, 1.45, .5)
    for px in (-1.4, 1.4): part(px, .3, .6, 1.72, .6)


# ---------- light ----------
def sky(night):
    w = bpy.data.worlds.new("W"); bpy.context.scene.world = w; w.use_nodes = True
    b = w.node_tree.nodes["Background"]
    if night:
        b.inputs[0].default_value = (.018, .045, .16, 1); b.inputs[1].default_value = .42
    else:
        b.inputs[0].default_value = (.8, .82, .85, 1); b.inputs[1].default_value = .9
        light("AREA", (-3, -6, 22), (1, 1, 1), 1500, 12, target=(0, 6, 0))


LAMPS_ON = [None]       # seconds: the street lamps click on one after the other from here. None: they are on


def street_lamps(level):
    """Warm lamps on wall brackets, one side then the other."""
    spots = []; m = mat("lamp", (1, .6, .25), emit=(1, .5, .16), strength=45); s = mat("steel_dark", (.05, .05, .055), .45, .8)
    for sx, y in [(sx, z) for sx, y in ((-1, 3.5), (1, 11), (-1, 19), (1, 28)) for z in tiles(y, 33)]:
        x = sx * (WALL - 1.5)
        tube("arm", [(sx * WALL, y, 6.1), (sx * (WALL - .7), y, 6.45), (x, y, 6.4)], .035, s)
        box(s, (x, y, 6.36), (.62, .2, .1)); box(m, (x, y, 6.3), (.5, .14, .03))
        spots.append(light("SPOT", (x, y, 6.25), (1, .52, .2), {3: 2200}.get(level, 900 if level > 3 else 420), .15, target=(x * .75, y, 0), spot=2.3))
    if LAMPS_ON[0] is not None:
        full = spots[0].data.energy; glow = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]

        def click(t, frame, on=LAMPS_ON[0]):                           # a cold start: one flash, dark, then on
            q = t - on; v = 0 if q < 0 or .08 < q < .16 else 1; glow.default_value = .3 + 44.7 * v
            for o in spots: o.data.energy = full * v
        kit.clocks.append(click)
    # cool light from the far crossing, and a soft blue fill from above the roofs
    light("AREA", (0, 40, 7), (.12, .38, 1), 1500 if level >= 3 else 3200, 7, target=(0, 10, 1), ride=True).visible_glossy = False
    light("AREA", (-2, -7, 13), (.07, .22, 1), {3: 800}.get(level, 260 if level > 3 else 520), 7, target=(0, 6, 0), ride=True).visible_glossy = False
    if level >= 3: light("AREA", (0, 41, 1), (1, .4, .14), 900, 6, target=(0, 47, 9)).visible_glossy = False


def headlights(level, size=1, beams=True):
    light("AREA", (-3.4, -4.2, 4.2), (1, .8, .6), 95 if level >= 3 else 22, 1.6, target=(TAXI[0], 0, .8), ride=True).visible_glossy = False   # shop light on the car
    if not beams: return
    x, y, a = TAXI; f = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-f.y, f.x, 0))
    for k in (-1, 1):
        p = Vector((x, y, .72 * size)) + (f * 2.42 + s * .62 * k) * size
        light("SPOT", p, (1, .86, .62), 80, .06, target=p + f * 6 + Vector((0, 0, -.62)), spot=.95, blend=.8, ride=True)


# ---------- step 3: old buildings ----------
def room_lights():
    """Lit windows: uneven, like a room with a lamp in it, not a flat glowing card."""
    out = []
    for name, c, st in (("win_warm", (1, .46, .15), 1.9), ("win_cool", (.42, .85, 1), 1.2), ("win_amber", (1, .28, .06), 1.6), ("win_dim", (1, .4, .12), .55)):
        new = name not in kit._mats; m = mat(name, (.05, .04, .03), .12, emit=c, strength=st); out.append(m)
        if new:
            N, L = m.node_tree.nodes, m.node_tree.links; g = N.new("ShaderNodeNewGeometry"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.7
            k = N.new("ShaderNodeMapRange"); k.inputs["From Min"].default_value = .36; k.inputs["From Max"].default_value = .68; k.inputs["To Min"].default_value = st * .12; k.inputs["To Max"].default_value = st * 1.7
            L.new(g.outputs["Position"], n.inputs["Vector"]); L.new(n.outputs[0], k.inputs[0]); L.new(k.outputs[0], N["Principled BSDF"].inputs["Emission Strength"])
    return out


def building(sx, y0, w, h, wall, rng, shop):
    """One old walk-up block: shop below, windows, air-conditioners, ledges and pipes above."""
    X = sx * WALL; n = -sx                                  # n points to the road
    at = lambda d: X + n * d
    frame = mat("alu", (.45, .47, .48), .35, .9); dark = mat("glass_dark", (.012, .018, .025), .06, spec=.8)
    acw = mat("ac_white", (.62, .6, .54), .5); grille = mat("ac_grille", (.09, .09, .085), .6)
    steel = mat("steel_dark", (.05, .05, .055), .45, .8); pipe = mat("pipe", (.32, .3, .27), .5)
    conc = tex("concrete", "concrete_wall_006", .35, (1.5, 1.45, 1.4), grime=.6)
    warm = room_lights()
    G = 3.7
    box(wall, (X + sx * 3, y0 + w / 2, (h + G) / 2), (6, w, h - G))
    bays = max(2, round(w / 2.7)); bw = w / bays; floor = 3.05
    z = G
    box(conc, (at(.35), y0 + w / 2, G + .06), (.9, w - .06, .16))       # canopy above the shops
    while z + floor < h:
        if rng.random() < .75: box(conc, (at(.09), y0 + w / 2, z + floor - .1), (.24, w - .02, .13))
        for i in range(bays):
            c = y0 + (i + .5) * bw; ww, wh = min(1.65, bw - .7), 1.35; zc = z + 1.55
            lit = rng.random() < .42; pane = rng.choice(warm) if lit else dark
            box(pane, (at(.012), c, zc), (.03, ww, wh))
            for dy in (-ww / 2, -ww / 6, ww / 6, ww / 2): box(frame, (at(.045), c + dy, zc), (.07, .05, wh + .06))
            for dz in (-wh / 2, wh * .18, wh / 2): box(frame, (at(.045), c, zc + dz), (.07, ww + .06, .05))
            if lit and rng.random() < .6:                              # half-drawn curtain
                box(mat("curtain%d" % (i % 3), [(.5, .12, .08), (.1, .25, .22), (.5, .36, .16)][i % 3], .9), (at(.02), c + ww * .22, zc), (.035, ww * .5, wh - .05))
            r = rng.random()
            if r < .62:                                                # window air-conditioner on a rack
                ay = c + rng.choice((-.35, .3)); az = zc - wh / 2 - .33
                box(acw, (at(.3), ay, az), (.52, .72, .44))
                box(grille, (at(.565), ay, az), (.012, .62, .34))
                for k in range(6): box(acw, (at(.574), ay, az - .15 + k * .06), (.012, .62, .014))
                box(steel, (at(.3), ay, az - .25), (.62, .8, .035))
                tube("drip", [(at(.5), ay + .3, az - .2), (at(.12), ay + .42, az - .5), (at(.08), ay + .42, z - .6)], .012, pipe, res=1)
            elif r < .8:                                               # metal window cage with washing
                for k in range(9): box(steel, (at(.55), c - ww / 2 + k * ww / 8, zc - .05), (.018, .018, wh))
                for dz in (-wh / 2 - .05, 0, wh / 2 - .05): box(steel, (at(.55), c, zc + dz), (.02, ww, .02))
                for dy in (-ww / 2, ww / 2): box(steel, (at(.28), c + dy, zc - wh / 2 - .05), (.55, .02, .02))
                for k in range(4):
                    col = rng.choice(((.6, .1, .08), (.1, .2, .5), (.7, .6, .4), (.08, .35, .3)))
                    box(mat("cloth%d" % int(col[0] * 100), col, .9), (at(.4), c - ww / 2 + .25 + k * .36, zc - .22), (.02, .28, .55))
        z += floor
    for dy in (.18, w - .25):                                          # drain pipes
        tube("pipe", [(at(.09), y0 + dy, G + .2), (at(.09), y0 + dy, h)], .055, pipe, res=2)
    box(conc, (at(-.1), y0 + w / 2, h + .15), (.6, w, .5))
    # ground floor: tiled piers, shutters or a lit shop
    tile = tex("pier_tile", "long_white_tiles", .9, (.5, .62, .56), .6, grime=.5)
    bays = max(1, round(w / 3.6)); bw = w / bays
    for i in range(bays + 1): box(tile, (at(-.1), y0 + min(max(i * bw, .2), w - .2), G / 2), (.35, .42, G))
    for i in range(bays):
        c = y0 + (i + .5) * bw; o = bw - .42
        box(mat("fascia", (.03, .03, .035), .5), (at(-.12), c, G - .3), (.3, o, .62))
        if (shop + i) % 3 == 1:
            sh = tex("shutter%d" % (i % 2), "painted_metal_shutter", .5, [(.35, .75, .6), (.85, .6, .35)][i % 2], .7, grime=.55)
            box(sh, (at(-.3), c, 1.55), (.06, o, 3.1)); box(steel, (at(-.24), c, .1), (.06, o, .1))
        else:
            shop_inside(sx, c, o, rng)
    return


def fruit(m, x, y, z, r=.055):
    """One round fruit; all fruit of a colour share a mesh."""
    me = bpy.data.meshes.get("fruit_" + m.name)
    if me is None:
        me = bpy.data.meshes.new("fruit_" + m.name); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.materials.append(m)
    o = link(bpy.data.objects.new("fruit", me)); o.location = (x, y, z); o.scale = (r, r, r * .93)


LABELS = (((.55, .03, .02), (.9, .75, .3)), ((.03, .22, .08), (.92, .9, .8)), ((.6, .3, .03), (.75, .05, .03)), ((.05, .1, .4), (.95, .95, .92)), ((.12, .05, .02), (.95, .8, .35)),
          ((.75, .7, .6), (.65, .03, .03)), ((.02, .3, .32), (.95, .85, .3)), ((.7, .45, .05), (.1, .25, .08)), ((.3, .02, .06), (.95, .92, .85)), ((.8, .78, .72), (.03, .15, .5)))
SIZES = {"bottle": (.085, .33), "can": (.075, .14), "jar": (.115, .19), "pack": (.15, .25), "tin": (.17, .23)}   # width, height in metres
# outlines from bottom to top: height, radius, part above it (0 body, 1 paper label, 2 cap)
SHAPES = {"bottle": ((0, .5, 0), (.12, .5, 1), (.52, .5, 0), (.66, .42, 0), (.78, .17, 0), (.9, .16, 2), (1, .17, 2)),
          "can": ((0, .44, 2), (.06, .5, 0), (.2, .5, 1), (.72, .5, 0), (.94, .5, 2), (1, .43, 2)),
          "jar": ((0, .46, 0), (.1, .5, 1), (.62, .5, 0), (.76, .44, 2), (1, .44, 2)),
          "pack": ((0, .5, 0), (.3, .5, 1), (.72, .5, 0), (1, .5, 0)),
          "tin": ((0, .5, 0), (.16, .5, 1), (.8, .5, 0), (.96, .5, 2), (1, .46, 2))}


def goods(near, kind, k, at, w, h):
    """One product on a shelf, with a paper label and a cap. The same product shares one mesh."""
    base, paper = LABELS[k]
    if not near: return box(mat("good%d" % k, base, .35), (at[0], at[1], at[2] + h / 2), (w, w, h))
    me = bpy.data.meshes.get(f"{kind}{k}")
    if me is None:
        P = SHAPES[kind]; round_ = kind in ("bottle", "can", "jar"); glass = kind in ("bottle", "jar"); n, grow = (12, 1) if round_ else (4, 1.414)
        v = [(r * grow * math.cos(2 * PI * (j + .5) / n), r * grow * math.sin(2 * PI * (j + .5) / n), z) for z, r, _ in P for j in range(n)]
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(P) - 1) for j in range(n)] + [tuple(range((len(P) - 1) * n, len(P) * n))]
        me = bpy.data.meshes.new(f"{kind}{k}"); me.from_pydata(v, [], f)
        me.materials.append(mat(f"body_{glass}{k}", tuple(x * (.6 if glass else 1) for x in base), .08 if glass else .3, coat=.6 if glass else 0)); me.materials.append(mat(f"paper{k}", paper, .55))
        me.materials.append(mat("cap_gold", (.8, .6, .25), .3, .9) if k % 2 else mat("cap_red", (.6, .03, .02), .35))
        me.polygons.foreach_set("material_index", [P[i][2] for i in range(len(P) - 1) for _ in range(n)] + [P[-1][2]])
        if round_: me.shade_smooth(); me.set_sharp_from_angle(angle=.7)
    ob = link(bpy.data.objects.new("good", me)); ob.location = at; ob.scale = (w, w, h)


def shop_inside(sx, c, o, rng):
    """A shop you can see into: tiled room, full shelves on three sides, boxes of fruit at the door."""
    X = sx * WALL; d = lambda k: X + sx * k
    wallm = [tex("shop_a", "long_white_tiles", .9, (.55, .8, .66), .6, grime=.3), tex("shop_b", "long_white_tiles", .9, (.95, .8, .55), .6, grime=.3), tex("shop_c", "painted_plaster_wall", .4, (1, .5, .34), grime=.4)][rng.randrange(3)]
    shelf = mat("shelf", (.09, .05, .03), .5)
    box(wallm, (d(2.5), c, 1.6), (.1, o, 3.2)); box(mat("shop_ceil", (.2, .18, .15), .7), (d(1.3), c, 3.15), (2.4, o, .1)); box(mat("shop_floor", (.18, .13, .09), .2), (d(1.3), c, .08), (2.6, o, .16))
    for e in (-1, 1): box(wallm, (d(1.3), c + e * o / 2, 1.6), (2.4, .08, 3.2))
    near = c < 16                                                      # far shops keep plain packets: too small to tell

    def row(put, a, end):                                              # runs of the same product, the way a shop stacks them
        while a < end - .05:
            kind = rng.choice(("bottle", "bottle", "can", "jar", "jar", "pack", "pack", "tin")); k = rng.randrange(len(LABELS)); q = rng.uniform(.88, 1.15); w, h = (s * q for s in SIZES[kind])
            for _ in range(rng.randint(3, 7)):
                if a < end - w: put(kind, k, a + w / 2, w * .94, h)
                a += w
            a += rng.choice((0, 0, .03, .1))
    tag = mat("shelf_tag", (.85, .75, .25), .6, emit=(1, .8, .3), strength=.15)
    for lv in range(6):
        z = .3 + lv * .46
        box(shelf, (d(2.2), c, z), (.5, o - .1, .035)); box(tag, (d(1.945), c, z), (.008, o - .15, .03))
        row(lambda kind, k, a, w, h: goods(near, kind, k, (d(2.05), a, z + .018), w, h), c - o / 2 + .1, c + o / 2 - .2)
        for e in (-1, 1):                                              # the two side walls
            yy = c + e * (o / 2 - .2); box(shelf, (d(1.15), yy, z), (2.0, .32, .035)); box(tag, (d(1.15), yy - e * .163, z), (1.9, .008, .03))
            row(lambda kind, k, a, w, h: goods(near, kind, k, (d(a), yy - e * .06, z + .018), w, h), .18, 1.95)
    foam = mat("foam", (.62, .62, .58), .6); wood = tex("crate", "concrete_wall_006", .8, (1.3, .75, .4), grime=.5)
    kinds = [mat("orange", (.8, .2, .01), .4), mat("apple", (.55, .02, .02), .25), mat("lime", (.2, .42, .04), .4), mat("lemon", (.8, .5, .03), .4)]
    for k in range(3):                                                 # boxes of fruit on stands at the door
        y = c - o / 3 + k * o / 3; w, x0 = o / 3 - .1, d(-.3); m = kinds[rng.randrange(4)]; bx = foam if rng.random() < .5 else wood
        box(wood, (x0, y, .35), (.5, w, .44))
        for q in (-1, 1): box(bx, (x0 + q * .27, y, .64), (.03, w, .16)); box(bx, (x0, y + q * w / 2, .64), (.56, .03, .16))
        for i in range(5):
            for j in range(int(w / .112)): fruit(m, x0 - .22 + i * .11, y - w / 2 + .07 + j * .112, .67 + rng.uniform(0, .06))
        box(mat("price", (.8, .75, .2), .6), (x0 - sx * .27, y, .78), (.012, .2, .14))
    tl = mat("tube_white", (1, .95, .85), emit=(1, .84, .6), strength=9)
    for e in (-.5, .5): box(tl, (d(.9), c + e, 3.05), (1.2, .06, .05))
    for q in (-.28, .28):                                              # red lamp shades over the stands
        y = c + q * o; tube("cord", [(d(-.2), y, 3.1), (d(-.2), y, 2.35)], .006, shelf, res=1)
        box(mat("shade", (.7, .02, .01), .4, emit=(1, .03, .01), strength=.6), (d(-.2), y, 2.3), (.26, .26, .16)); box(tl, (d(-.2), y, 2.2), (.1, .1, .05))
    light("AREA", (d(.6), c, 2.9), (1, .7, .38), 60, 1.3, target=(d(-1.2), c, .3)).visible_glossy = False


def lightbox(sx, y, w, body, bg, fg, font="NotoSansHK"):
    """Plastic light-box shop sign above the door, reading from the road."""
    X = sx * (WALL - .42); n = -sx
    box(mat("steel_dark", (.05, .05, .055), .45, .8), (X, y, 3.42), (.22, w + .1, .82))
    box(mat("lb_%s" % body, bg, .35, emit=bg, strength=1.1), (X + n * .115, y, 3.42), (.02, w, .72))
    text(body, font, .56, mat("lbt_%s" % body, fg, .4, emit=fg, strength=2.2), (X + n * .135, y, 3.40), (PI / 2, 0, n * PI / 2), .004, spacing=1.12)


def buildings():
    rng = random.Random(8)
    walls = [tex("w_teal", "blue_plaster_weathered", .3, (.75, .95, .9), grime=.6), tex("w_red", "peeling_painted_wall", .3, (1, .72, .6), grime=.6),
             tex("w_tile", "long_white_tiles", .7, (.8, .82, .66), .8, grime=.65), tex("w_ochre", "painted_plaster_wall", .3, (1.0, .66, .32), grime=.65),
             tex("w_green", "rectangular_facade_tiles", .8, (1.0, 1.7, 1.35), .8, grime=.5), tex("w_blue", "painted_plaster_wall", .3, (.42, .62, .85), grime=.6)]
    for sx, order in ((1, (1, 4, 3, 0, 2, 5, 1)), (-1, (0, 3, 2, 1, 5, 4, 0))):
        for y in tiles(-7.0, 51.6):
            for i, k in enumerate(order):
                w = (7.2, 6.4, 7.6, 7, 8, 7.4, 8)[i]; h = (16, 20, 15.5, 22, 18, 24, 21)[(i + (sx > 0) * 2) % 7]
                building(sx, y, w, h, walls[k], rng, i + (sx > 0)); y += w
    # far crossing
    far = walls[5]; box(far, (0, 48, 13), (24, 4, 26))
    lit, fr, dk = room_lights(), mat("alu", (.45, .47, .48), .35, .9), mat("glass_dark", (.012, .018, .025), .06, spec=.8)
    for j in range(8):
        box(tex("concrete", "concrete_wall_006", .35, (1.5, 1.45, 1.4), grime=.6), (0, 45.9, 2.6 + j * 2.9), (24, .3, .16))
        for i in range(17):
            x, z = -11 + i * 1.4, 4.1 + j * 2.9
            box(rng.choice(lit) if rng.random() < .36 else dk, (x, 45.97, z), (.95, .06, 1.2)); box(fr, (x, 45.92, z), (.05, .06, 1.2)); box(fr, (x, 45.92, z + .2), (.95, .06, .05))
            if rng.random() < .4: box(mat("ac_white", (.62, .6, .54), .5), (x, 45.75, z - .9), (.7, .4, .4))
    # shop signs
    for a in ((1, 3.3, 2.9, "五金雜貨", (.75, .06, .03), (1, .85, .5)), (1, 10.2, 3, "海味", (.03, .2, .6), (1, .95, .85)), (1, 16.5, 3, "涼茶", (.04, .4, .2), (1, .95, .8)),
              (-1, 4, 3, "雲吞麵", (.75, .06, .03), (1, .85, .5)), (-1, 11.5, 3, "文具", (.03, .22, .6), (1, .95, .85)), (-1, 18.5, 3, "眼鏡", (.75, .06, .04), (1, .9, .7))):
        for y in tiles(a[1], 51.6): lightbox(a[0], y, *a[2:])
    # cables across the road and along the walls
    blk = mat("cable", (.012, .012, .014), .6)
    for a, b, d in (((-WALL, 5, 9.6), (WALL, 7, 10.4), .7), ((-WALL, 8, 12), (WALL, 6.5, 11.2), .8), ((-WALL, 15, 9), (WALL, 17, 10), .8), ((-WALL, 24, 11), (WALL, 23, 9.8), .7)):
        for k, a, b in [(k, (a[0], y, a[2]), (b[0], y + b[1] - a[1], b[2])) for k in range(3) for y in tiles(a[1], 33)]: tube("cable", sag(Vector(a) + Vector((0, k * .13, k * .09)), Vector(b) + Vector((0, k * .2, -k * .05)), d + k * .09), .012, blk, res=1)
    for sx in (-1, 1):
        for k in range(4):
            pts = [(sx * (WALL - .13), y, 3.95 + k * .05 + .05 * math.sin(y * 1.7 + k)) for y in range(-6 - back(), 40)]
            tube("cable", pts, .013, blk, res=1)


# ---------- the road ----------
def road(level):
    e = back(); wet = level >= 5; real = level >= 2                                # the real road comes with the taxi
    if not real:
        g = mat("clay", (.55, .55, .55), .8); box(g, (0, 18 - e / 2, -.05), (40, 70 + e, .1))
        for s in (-1, 1): box(g, (s * (KERB + .75), 18 - e / 2, .07), (1.5, 60 + e, .14))
        return
    me = bpy.data.meshes.new("road"); me.from_pydata([(-KERB, -12 - e, 0), (KERB, -12 - e, 0), (KERB, 46, 0), (-KERB, 46, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", [-KERB, -12 - e, KERB, -12 - e, KERB, 46, -KERB, 46])
    m = tex("asphalt", "asphalt_02", .32, (.62, .64, .7), bump=1.3, grime=.35); me.materials.append(m)
    link(bpy.data.objects.new("road", me))
    pav = tex("pavement", "rectangular_facade_tiles", .55, (1.25, 1.1, 1.0), .9, grime=.5)
    kerb = tex("concrete", "concrete_wall_006", .35, (1.5, 1.45, 1.4), grime=.6)
    for s in (-1, 1):
        box(pav, (s * (KERB + 1.05), 17 - e / 2, .065), (1.7, 58 + e, .13)); box(kerb, (s * (KERB + .1), 17 - e / 2, .07), (.2, 58 + e, .15))
    ye = mat("paint_yellow", (.75, .42, .03), .55); st = mat("iron", (.06, .06, .065), .4, .8)
    for s in (-1, 1):
        for d in (.22, .38): box(ye, (s * (KERB - d), 17 - e / 2, .003), (.085, 58 + e, .006))
    for s, y in [(s, z) for s, y in ((-1, .6), (1, 6.5), (-1, 12), (1, 18)) for z in tiles(y, 24)]:                # gully grates, flat in the gutter against the kerb
        x = s * (KERB - .68); box(st, (x, y, .003), (.36, .62, .006))
        for k in range(9): box(mat("cable", (.012, .012, .014), .6), (x, y - .26 + k * .065, .0045), (.29, .032, .005))
    if wet:
        for q in ("asphalt", "pavement", "concrete", "paint_yellow", "iron"): wet_surface(kit._mats[q], puddles=q in ("asphalt", "paint_yellow", "iron"), rain=level >= 6)


def wet_surface(m, puddles, rain):
    """Rain water: darker stone, a sheet of water in the low spots, a damp shine elsewhere."""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry"); ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = .62; ns.inputs["Detail"].default_value = 3.5
    L.new(geo.outputs["Position"], ns.inputs["Vector"])
    r = N.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"
    r.inputs["From Min"].default_value = .41 if puddles else .6; r.inputs["From Max"].default_value = .53 if puddles else .78
    L.new(ns.outputs[0], r.inputs[0]); mask = r.outputs[0]

    def feed(sock, mixtype, wet_val, damp):
        old = sock.links[0].from_socket if sock.links else None; val = None if old else sock.default_value
        mx = N.new("ShaderNodeMix"); mx.data_type = mixtype; i = (2, 3, 0) if mixtype == "FLOAT" else (6, 7, 2)
        L.new(mask, mx.inputs[0])
        mu = N.new("ShaderNodeMix"); mu.data_type = mixtype
        if mixtype == "RGBA": mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1; mu.inputs[7].default_value = (damp,) * 3 + (1,); src, o = mu.inputs[6], mu.outputs[2]
        else:
            mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = damp; src, o = mu.inputs[0], mu.outputs[0]
        if old: L.new(old, src)
        else: src.default_value = val
        L.new(o, mx.inputs[i[0]]); mx.inputs[i[1]].default_value = wet_val; L.new(mx.outputs[i[2]], sock)
    feed(b.inputs["Base Color"], "RGBA", (.012, .013, .016, 1), .42)
    feed(b.inputs["Roughness"], "FLOAT", .015, .33)
    for n in N:                                                        # water fills the grain
        if n.type == "NORMAL_MAP":
            k = N.new("ShaderNodeMapRange"); k.inputs["To Min"].default_value = .75; k.inputs["To Max"].default_value = .02
            L.new(mask, k.inputs[0]); L.new(k.outputs[0], n.inputs["Strength"])
    w = N.new("ShaderNodeTexNoise"); w.inputs["Scale"].default_value = 3.2; L.new(geo.outputs["Position"], w.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .05; bp.inputs["Distance"].default_value = .02
    h = w.outputs[0]
    if rain:                                                           # rings where drops land: each opens, fades and starts again
        def op(kind, *a):
            q = N.new("ShaderNodeMath"); q.operation = kind
            for i, k in enumerate(a):
                if hasattr(k, "links"): L.new(k, q.inputs[i])
                else: q.inputs[i].default_value = k
            return q.outputs[0]
        clock = N.new("ShaderNodeValue")
        for scale, rate, shift in ((3.6, 1.5, 0), (5.1, 1.9, 7.3)):
            mv = N.new("ShaderNodeVectorMath"); mv.inputs[1].default_value = (shift, shift * .6, 0); L.new(geo.outputs["Position"], mv.inputs[0])
            v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = scale; L.new(mv.outputs[0], v.inputs["Vector"])
            sp = N.new("ShaderNodeSeparateColor"); L.new(v.outputs["Color"], sp.inputs[0])
            age = op("FRACT", op("MULTIPLY_ADD", clock.outputs[0], rate, sp.outputs[0]))
            away = op("SUBTRACT", v.outputs["Distance"], op("MULTIPLY", age, .42))                        # distance from the ring front
            near = op("MAXIMUM", op("SUBTRACT", 1.0, op("MULTIPLY", op("ABSOLUTE", away), 9.0)), 0.0)
            ring = op("MULTIPLY", op("SINE", op("MULTIPLY", away, 70.0)), op("MULTIPLY", near, op("SUBTRACT", 1.0, age)))
            h = op("ADD", h, op("MULTIPLY", ring, op("LESS_THAN", sp.outputs[1], .7)))
        bp.inputs["Strength"].default_value = .2
        kit.clocks.append(lambda t, frame: setattr(clock.outputs[0], "default_value", t))
    L.new(h, bp.inputs["Height"])
    nm = b.inputs["Normal"]
    if nm.links: L.new(nm.links[0].from_socket, bp.inputs["Normal"])
    L.new(bp.outputs[0], nm)


# ---------- step 4: neon ----------
def neon_mat(c, key, s=13):
    """Each sign has its own glass, so each can flicker on its own."""
    return mat("neon_%.2f_%.2f_%.2f_%s" % (*c, key), c, .2, emit=c, strength=s)


LAYOUT = [0]            # 7: the sign places of cut 7, clear of the title in its whole view (check with layout7.py)
LANDS = [1, True]       # 1: each sign lights its wall. 0: the signs glow but light nothing. Second: the signs still show in puddles when 0
SIGNS = 28              # the nine signs come back every so many metres when the taxi drives
SWITCH_ON = [None]      # time in seconds when the first sign is switched on; None = already on


def flicker(t, beat, tired):
    """Brightness of one sign at time t. Nearly steady; the tired one drops out now and then."""
    v = 1 + .035 * math.sin(t * 31 + beat * 2.1) * math.sin(t * 7.3 + beat)
    if tired:
        q = (t + 1.5) % 2.1                                            # lit at time 0, so a still never shows it off
        if q < .09 or .17 < q < .25 or .42 < q < .46: v = .12
    if SWITCH_ON[0] is not None:                                       # start-up: two short flashes, then on
        q = t - SWITCH_ON[0] - beat * .13
        v = 0 if q < 0 or .06 < q < .13 or .2 < q < .25 else v * (.7 if q < .25 else 1)
    return v


def neon_sign(sx, y, z, body, c, border, size=.95, vertical=True, font="ChironGoRoundTC", reach=.55, beat=0, tired=False):
    """Steel box on two brackets. Letters and border are bent glass tubes."""
    n = len(body); w = size * 1.42 if vertical else size * n * 1.1 + .4; h = size * n * 1.1 + .45 if vertical else size * 1.55
    x = sx * (WALL - reach - w / 2); steel = mat("steel_dark", (.05, .05, .055), .45, .8)
    back = mat("sign_back_%.1f%.1f" % c[:2], tuple(.02 + .05 * v for v in c), .35, coat=.5)
    box(back, (x, y, z), (w, .2, h));
    for dz in (-h / 2, h / 2): box(steel, (x, y, z + dz), (w + .08, .26, .06))
    for dx in (-w / 2, w / 2): box(steel, (x + dx, y, z), (.06, .26, h))
    f = y - .16
    text("\n".join(body) if vertical else body, font, size, neon_mat(c, body), (x, f, z), outline=size * .017, line=.92 if vertical else 1, spacing=1.0)
    for k, (ins, col) in enumerate(((.09, border), (.16, c))):
        a, b = w / 2 - ins, h / 2 - ins; r = .1
        pts = [(x + sxx * (a - r) + r * math.cos(t), f, z + szz * (b - r) + r * math.sin(t)) for sxx, szz, t0 in ((1, 1, 0), (-1, 1, PI / 2), (-1, -1, PI), (1, -1, 1.5 * PI)) for t in [t0 + j * PI / 10 for j in range(6)]]
        if k == 0: tube("border", pts, .016, neon_mat(border, body), closed=True, res=2)
    if not LANDS[0]:                                                   # the tubes glow but light nothing around them
        for o in bpy.context.scene.collection.objects:
            if o.type in ("FONT", "CURVE") and o.data.materials and o.data.materials[0].name.startswith("neon_"): o.visible_diffuse = False; o.visible_glossy = LANDS[1]; o.data.materials[0].cycles.emission_sampling = "NONE"   # both are needed
    glass = mat("clip", (.7, .7, .7), .2, .2)
    for dx in (-w / 2 + .09, w / 2 - .09):
        for j in range(int(h / .7)): box(glass, (x + dx, f + .05, z - h / 2 + .4 + j * .7), (.03, .1, .02))
    wall = sx * WALL
    for dz in (h * .38, -h * .38):                                     # brackets and stays
        tube("bracket", [(wall, y, z + dz), (x, y, z + dz)], .035, steel)
        tube("stay", [(wall, y + .8, z + dz + .7), (x + sx * w * .3, y, z + dz + .05)], .012, steel, res=1)
        tube("stay", [(wall, y - .8, z + dz + .7), (x + sx * w * .3, y, z + dz + .05)], .012, steel, res=1)
    tube("feed", sag((wall, y + .1, z + h * .3), (x + sx * w * .4, y + .12, z + h * .2), .25), .014, mat("cable", (.012, .012, .014), .6), res=1)
    power = 80 * size * LANDS[0]
    lamp = light("AREA", (x, y - .5, z), c, power, max(.8, h * .55), target=(x - sx * 1.5, y - 5, 0)); lamp.visible_glossy = False   # puddles mirror the tubes, not this helper light
    wash = light("AREA", (x - sx * .2, y - .7, z), c, power * 2.5 if DRIVE else 0, max(.8, h * .6), target=(wall, y - 2.6, z - .4)); wash.visible_glossy = False   # and the wall beside the sign takes its colour
    tubes = [neon_mat(k, body).node_tree.nodes["Principled BSDF"].inputs["Emission Strength"] for k in (c, border)]

    def buzz(t, frame):
        v = flicker(t, beat, tired); lamp.data.energy = power * v; wash.data.energy = power * v * (2.5 if DRIVE else 0)
        for q in tubes: q.default_value = .15 + 12.85 * v
    kit.clocks.append(buzz)


def neon_row(sx, y, z, body, c, border, size, **k):
    """One sign, and its copies down the street when the taxi drives. Signs then pass close to the camera, so the big ones shrink and stay near their wall."""
    if DRIVE: size = min(size, 1.1); k["reach"] = min(k.get("reach", .55), .9)
    for v in tiles(y, SIGNS): neon_sign(sx, v, z, body, c, border, size, **k)


# side, metres along the road, height of the middle, letters, letter colour, border colour, size, options
ROWS7 = ((1, 17, 5.9, "紅傘茶餐廳", RED, AMBER, .8, dict(beat=0)), (1, 9, 4.9, "夜雨跌打", GREEN, WHITE, .72, dict(beat=2)), (1, 23, 5.4, "八步藥房", GREEN, WHITE, .9, dict(beat=6, reach=.4)),
         (1, 1.5, 7.0, "子時粥麵", AMBER, RED, 1.0, dict(beat=8, reach=.9)), (-1, 24.5, 6.2, "霧港旅館", CYAN, PINK, .95, dict(beat=1)), (-1, 30.5, 6.2, "滿燈酒樓", AMBER, RED, 1.0, dict(beat=3)),
         (-1, 4, 7.4, "三更糖水", PINK, CYAN, 1.0, dict(beat=4, tired=True)), (-1, 8, 5.6, "月巷理髮", ICE, PINK, .9, dict(beat=7)))


def neon():
    if LAYOUT[0] == 7:
        for *a, k in ROWS7: neon_row(*a, **k)
        return
    # each sign stands clear of the others for the whole camera move: run layout.py before moving one
    neon_row(1, 4.6, 7.2, "紅傘茶餐廳", RED, AMBER, .92, beat=0)
    neon_row(-1, 10.5, 8.9, "霧港旅館", CYAN, PINK, 1.05, beat=1)
    neon_row(1, 9.6, 9.2, "夜雨跌打", GREEN, WHITE, .95, reach=.4, beat=2)
    neon_row(-1, 15.5, 5.3, "滿燈酒樓", AMBER, RED, 1.15, reach=1.2, beat=3)
    neon_row(1, 14.5, 5.5, "三更糖水", PINK, CYAN, 1.05, reach=.8, beat=4, tired=True)
    neon_row(-1, 20.5, 13.4, "長雨大押", RED, GREEN, 1.45, reach=2.3, beat=5)
    neon_row(1, 21, 14.6, "八步藥房", GREEN, WHITE, 1.45, reach=1.5, beat=6)
    neon_row(-1, 26, 8.0, "月巷理髮", ICE, PINK, 1.55, reach=3.4, beat=7)
    neon_row(1, 29, 6.4, "子時粥麵", AMBER, RED, 1.5, reach=1.2, beat=8)
    # pink spill on the pavement behind the taxi
    X = WALL - .3
    if LANDS[0]: [light("AREA", (X - .3, y, 2.5), PINK, 40, .8, target=(0, y - 2.6, 0)) for y in tiles(6.6, SIGNS)]


# ---------- step 6: rain and lens ----------
def rain(cam):
    """Three sheets of streaks that fall and loop, plus splashes on the road and on the car. Call after flush()."""
    rng = random.Random(3); m = mat("rain", (.75, .85, 1), .1, emit=(.55, .72, 1), strength=.55, alpha=.28); H, LEAN = 13, .09
    N, L = m.node_tree.nodes, m.node_tree.links; tc = N.new("ShaderNodeTexCoord"); xy = N.new("ShaderNodeSeparateXYZ"); fade = N.new("ShaderNodeMapRange")   # thin against the sky, as before over the street
    for k, v in (("From Min", .5), ("From Max", .8), ("To Min", .28), ("To Max", SKY_RAIN)): fade.inputs[k].default_value = v
    L.new(tc.outputs["Window"], xy.inputs[0]); L.new(xy.outputs["Y"], fade.inputs[0]); L.new(fade.outputs[0], N["Principled BSDF"].inputs["Alpha"])
    path = EYES or [(cam.x + math.sin(HEAD) * k * .25, cam.y + math.cos(HEAD) * k * .25) for k in range(-4, 8)]
    for count, speed in ((2600, 8.2), (2600, 9.1), (2000, 10.3)):      # metres per second
        v, f = [], []
        for i in range(count):
            y = -6.6 + 30 * rng.random() ** 1.6; x = rng.uniform(-WALL, WALL + 1.2); z = rng.uniform(0, H)
            ln = rng.uniform(.24, .52); d = min(math.dist((x, y), p) for p in path)
            if d < 1.1: continue
            r = .0012 + .00034 * d
            for up in (0, H):                                          # the same sheet twice, one above the other
                k = len(v); X = x + LEAN * up; Z = z + up
                v += [(X - r, y, Z), (X + r, y, Z), (X + r + ln * LEAN, y, Z + ln), (X - r + ln * LEAN, y, Z + ln)]; f.append((k, k + 1, k + 2, k + 3))
        me = bpy.data.meshes.new("rain"); me.from_pydata(v, [], f); me.materials.append(m)
        o = link(bpy.data.objects.new("rain", me)); o.visible_shadow = False; o.visible_diffuse = False

        def fall(t, frame, o=o, speed=speed):
            z = (speed * t) % H; o.location = (-LEAN * z, 0, -z)
        kit.clocks.append(fall)
    # splashes: eight sets, each lives three frames (small crown, wide crown, last drops)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
    s = mat("splash", (.9, .95, 1), .05, emit=(.7, .8, 1), strength=.6, alpha=.5); sets = []; tx, ty, ta = TAXI
    for k in range(8):
        spots = [(rng.uniform(-KERB, KERB), -5.8 + 14 * rng.random() ** 1.5, 0) for _ in range(150)]
        for i in range(120):                                           # on the roof, bonnet and boot
            a, b = rng.uniform(-2.3, 2.3), rng.uniform(-.8, .8); x, y = tx + a * math.cos(ta) - b * math.sin(ta), ty + a * math.sin(ta) + b * math.cos(ta)
            ok, loc, nrm, *_ = sc.ray_cast(dg, (x, y, 2.6), (0, 0, -1))
            if ok and loc.z > .5 and nrm.z > .5: spots.append(tuple(loc))
        stages = []
        for rad, high, q in ((.012, .03, .0032), (.04, .055, .0026), (.07, .03, .002)):
            v, f = [], []
            for x, y, z in spots:
                for j in range(7):
                    a = rng.uniform(0, 2 * PI); r = rad * rng.uniform(.6, 1.2); h = z + high * rng.uniform(.3, 1.1); n = len(v); px, py = x + r * math.cos(a), y + r * math.sin(a)
                    v += [(px - q, py, h), (px + q, py, h), (px + q, py, h + 2.6 * q), (px - q, py, h + 2.6 * q)]; f.append((n, n + 1, n + 2, n + 3))
            me = bpy.data.meshes.new("splash"); me.from_pydata(v, [], f); me.materials.append(s); o = link(bpy.data.objects.new("splash", me)); o.visible_shadow = False; stages.append(o)
        sets.append(stages)

    def splash(t, frame):
        for k, stages in enumerate(sets):
            for g, o in enumerate(stages): o.hide_render = (frame - g) % 8 != k
    kit.clocks.append(splash)


# ---------- camera and picture ----------
def camera(level, view):
    """view: "full" (film frame), "words" (same place, wider lens: a title above, a prompt below) or "taxi" (close)."""
    c = bpy.data.cameras.new("Cam"); o = link(bpy.data.objects.new("Cam", c)); sc = bpy.context.scene; sc.camera = o
    if view == "taxi":
        c.lens = 42; c.sensor_width = 36; o.location = (-1.75, -6.6, 1.25)
        o.rotation_euler = (Vector((.68, 0, .84)) - o.location).to_track_quat("-Z", "Y").to_euler()
    else:
        c.sensor_fit = "VERTICAL"; c.sensor_height = 36; c.lens, c.shift_y = (18.4, .069) if view == "words" else (27, .205)
        o.location = CAM; o.rotation_euler = (PI / 2, 0, -HEAD)
    if level >= 6:
        c.dof.use_dof = True; c.dof.aperture_fstop = 2.2 if view == "taxi" else 1.5; c.dof.focus_distance = 5.2 if view == "taxi" else 5.9
        if DRIVE: c.dof.aperture_fstop = .22 if view == "words" else .47         # the soft street has to show on a phone: about 7 pixels of blur far away in a 960 high picture
    return o


EYES = []               # every camera place of the shot, so that no drop hangs right in front of the lens


def look(keys, t):
    """Where the camera is at time t. A key: {"t", "at": [x, y, z], "aim": [x, y, z], "lens", "shift", "focus", "stop"}; places are measured from the taxi.
    "world": metres already driven at which the place was measured; such a key stays with the street, not with the taxi. "cut": jump here, do not travel."""
    def place(k):
        dy = DRIVE["start"] + DRIVE["speed"] * t - k["world"] if "world" in k else 0
        return [Vector(k["at"]) + Vector((0, dy, 0)), Vector(k["aim"]) + Vector((0, dy, 0))]
    i = max([n for n, k in enumerate(keys) if k["t"] <= t + 1e-6] or [0]); a = keys[i]; b = keys[min(i + 1, len(keys) - 1)]
    u = 0 if b is a or b.get("cut") else min(1, max(0, (t - a["t"]) / (b["t"] - a["t"]))); u = u * u * (3 - 2 * u) if not b.get("even") else u
    (p, q), (p2, q2) = place(a), place(b); mix = lambda n: a[n] * (b[n] / a[n]) ** u
    return p.lerp(p2, u), q.lerp(q2, u), mix("lens"), a["shift"] + (b["shift"] - a["shift"]) * u, mix("focus"), mix("stop")


def fly(cam, keys, t):
    at, aim, lens, shift, focus, stop = look(keys, t); c = cam.data; cam.location = at; cam.rotation_euler = (aim - at).to_track_quat("-Z", "Y").to_euler()
    c.sensor_fit = "VERTICAL"; c.sensor_height = 36; c.lens = lens; c.shift_y = shift; c.dof.focus_distance = focus; c.dof.aperture_fstop = stop


def grow(a, b):
    """The grey block car starts at the size of a raw Tripo file and grows to the real car between the times a and b."""
    o = bpy.data.objects["ride_clay"]; P = Vector((TAXI[0], TAXI[1], 0))

    def size(t, frame):
        u = min(1, max(0, (t - a) / (b - a))); k = RAW + (1 - RAW) * (1 + 1.9 * (u - 1) ** 3 + .9 * (u - 1) ** 2); o.scale = (k,) * 3; o.location = P * (1 - k)
    kit.clocks.append(size)


def push(cam, metres):
    """Move the camera down the road; the focus stays on the taxi."""
    cam.location = Vector(CAM) + Vector((math.sin(HEAD), math.cos(HEAD), .05)) * metres
    cam.data.dof.focus_distance = (6.6 if DRIVE else 5.9) - metres                    # driving: between the nose and the back of the car


def picture(level, size, samples, without=()):
    if 7 in without: level = min(level, 5)
    day = not level or 2 in without
    sc = bpy.context.scene; sc.render.engine = "CYCLES"
    device = os.environ.get("NEON_DEVICE", "CPU").upper()
    if device != "CPU":
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = device
        p.get_devices()
        if not any(d.type == device for d in p.devices):
            raise RuntimeError(f"Cycles backend {device} has no compatible device")
        for d in p.devices:
            d.use = d.type == device
    cy = sc.cycles; cy.device = "CPU" if device == "CPU" else "GPU"; cy.samples = samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .02
    cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"; cy.max_bounces = 7; cy.transparent_max_bounces = 16; cy.sample_clamp_indirect = 6; cy.seed = 4
    cy.caustics_reflective = cy.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast" if day else "AgX - Punchy"
    sc.view_settings.exposure = 0 if day else .6 if level >= 3 else .4
    vl = sc.view_layers[0]; vl.use_pass_mist = True
    if level: sc.world.mist_settings.start = 9; sc.world.mist_settings.depth = 48
    ng = bpy.data.node_groups.new("Comp", "CompositorNodeTree"); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, L = ng.nodes, ng.links; rl = N.new("CompositorNodeRLayers"); out = N.new("NodeGroupOutput"); img = rl.outputs["Image"]
    if level >= 6:                                                     # wet air between the buildings
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MIX"
        mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = .36
        L.new(rl.outputs["Mist"], mu.inputs[0]); L.new(mu.outputs[0], mx.inputs[0]); L.new(img, mx.inputs[6]); mx.inputs[7].default_value = (.05, .028, .11, 1); img = mx.outputs[2]
    if level >= 1:
        g = N.new("CompositorNodeGlare")
        for k, v in (("Type", "Bloom"), ("Threshold", 1.1), ("Strength", .2 if level < 4 else .3 if level < 6 else .38), ("Size", .55), ("Smoothness", .3)):
            try: g.inputs[k].default_value = v
            except Exception as e: print("glare", k, e, [i.name for i in g.inputs])
        L.new(img, g.inputs["Image"]); img = g.outputs["Image"]
    L.new(img, out.inputs[0])


def build(level, view="full", without=(), clay=False):
    """without: numbers of the steps to leave out, as they are numbered in the film. The rest of the scene stays as it is.
    1 size: the car keeps the size its Tripo file has, one metre · 2 light: plain daylight · 3 hero: the grey block car · 4 surfaces: grey walls
    5 light that lands: the signs glow but light nothing · 6 shine: a dry road · 7 air and lens: no rain, mist or lens blur"""
    if 7 in without: level = min(level, 5)
    kit.reset(); LANDS[:] = [0 if 5 in without else 1, level >= 5]; size = RAW if 1 in without else 1
    sky(level >= 1 and 2 not in without); cam = camera(level, view)
    if level < 3 or 4 in without: grey_scene(level)
    else: buildings()
    if level >= 2: road(min(level, 4) if 6 in without else level)
    if level >= 1 and 2 not in without: street_lamps(level)
    if level < 2 or 3 in without:
        grey_taxi(size)
        if level >= 2 and 2 not in without: headlights(level, beams=False)
    else:
        import taxi_portable as taxi
        root = taxi.build(TAXI, lights_on=True, rain=level >= 6, drives=bool(DRIVE))
        if size != 1: root.scale = (size,) * 3
        if clay:                                                       # the shape as Tripo makes it, before paint and glass
            g = mat("clay", (.55, .55, .55), .8)
            for o in bpy.data.objects:
                top = o
                while top.parent: top = top.parent
                if top == root and o.type in ("MESH", "CURVE", "FONT"):
                    for i in range(len(o.data.materials)): o.data.materials[i] = g
        if 2 not in without: headlights(level, size)
    if level >= 4: neon()
    flush()
    if level >= 6: rain(cam.location)
    if DRIVE: ride()
    kit.tick(0, 0); return cam


def film(plan, out, only=None, minutes=0):
    """plan: {"size": [w, h], "fps": n, "samples": n, "shots": [{"name", "level", "view", "frames", "t0", "push": [from, to], "switch_on", "without": [step numbers]}]}.
    One still per frame. A frame already on disk is skipped, so a stopped run goes on where it was.
    minutes: start no new frame after this long, so a long film can be made in parts."""
    P = json.load(open(plan)); fps = P["fps"]; t0 = time.time()
    for sh in P["shots"]:
        d = f"{out}/{sh['name']}"; n = sh["frames"]; use = sh.get("use", [[0, n - 1]])  # use: only these frames, the camera still moves over all of them
        todo = [i for i in range(n) if any(x <= i <= y for x, y in use) and not os.path.exists(f"{d}/{i:04d}.png")]
        if not todo or only and sh["name"] not in only: continue
        os.makedirs(d, exist_ok=True); SWITCH_ON[0] = sh.get("switch_on"); drive(sh.get("drive"), sh.get("start", 0)); t = time.time(); no = sh.get("without", ()); LAYOUT[0] = P.get("layout", 0); LAMPS_ON[0] = sh.get("lamps_on")
        keys = sh.get("keys"); EYES[:] = [tuple(look(keys, sh["t0"] + i / fps)[0][:2]) for i in range(0, n, 2)] if keys else []
        cam = build(sh["level"], sh.get("view", "full"), no, sh.get("clay", False)); picture(sh["level"], P["size"], P["samples"], no)
        sc = bpy.context.scene; sc.render.use_persistent_data = True; a, b = sh.get("push", (0, 0)); sh.get("grow") and grow(*sh["grow"]); print(f"SHOT {sh['name']} build {time.time() - t:.1f}s", flush=True)
        for i in todo:
            if minutes and time.time() - t0 > minutes * 60: print("PART OVER: time is up, run again for the rest", flush=True); return
            now = sh.get("t0", 0) + i / fps; kit.tick(now, round(now * fps)); fly(cam, keys, now) if keys else push(cam, a + (b - a) * i / max(1, n - 1))
            sc.render.filepath = f"{d}/part.png"; q = time.time(); bpy.ops.render.render(write_still=True); os.replace(f"{d}/part.png", f"{d}/{i:04d}.png"); time.sleep(float(os.environ.get("NEON_REST", "0")))  # rest: lets other programs use the graphics chip
            print(f"FRAME {sh['name']} {i + 1}/{n} {time.time() - q:.1f}s", flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--steps", default="6"); a.add_argument("--size", default="540x960"); a.add_argument("--samples", type=int, default=48)
    a.add_argument("--out", required=True); a.add_argument("--view", default="full", choices=("full", "words", "taxi")); a.add_argument("--tag", default="")
    a.add_argument("--push", type=float, default=0, help="metres down the road"); a.add_argument("--time", type=float, default=0, help="seconds"); a.add_argument("--save", action="store_true")
    a.add_argument("--drive", type=float, help="the taxi drives, metres per second"); a.add_argument("--start", type=float, default=0, help="metres already driven")
    a.add_argument("--without", default="", help="leave out these steps, 1 to 7, with commas")
    a.add_argument("--plan", help="shots file: render moving shots"); a.add_argument("--shots", help="only these shots of the plan, with commas"); a.add_argument("--minutes", type=float, default=0, help="stop after this long; run again for the rest")
    o = a.parse_args(sys.argv[sys.argv.index("--") + 1:]); size = tuple(map(int, o.size.split("x"))); os.makedirs(o.out, exist_ok=True)
    if o.drive is not None: drive(o.drive, o.start)
    for lv in [] if o.plan else map(int, o.steps.split(",")):
        t = time.time(); no = [int(v) for v in o.without.split(",") if v]; cam = build(lv, o.view, no); picture(lv, size, o.samples, no); kit.tick(o.time, round(o.time * 24))
        if o.view != "taxi": push(cam, o.push)
        variant = "-without-" + "-".join(map(str, sorted(set(no)))) if no else ""
        bpy.context.scene.render.filepath = f"{o.out}/{'taxi' if o.view == 'taxi' else 'step'}{lv}{'w' if o.view == 'words' else ''}{variant}{o.tag}.png"
        if o.save: bpy.ops.wm.save_as_mainfile(filepath=f"{o.out}/step{lv}{variant}{o.tag}.blend")
        b = time.time(); bpy.ops.render.render(write_still=True)
        print(f"DONE step {lv} build {b - t:.1f}s render {time.time() - b:.1f}s", flush=True)
    if o.plan: film(o.plan, o.out, o.shots and o.shots.split(","), o.minutes)
