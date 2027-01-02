"""Original procedural saloon taxi for use without a third-party model."""
import math

import bpy
from mathutils import Matrix

from kit import box, flush, link, mat, text


def build(place, lights_on=True, rain=False, drives=False):
    flush()
    prior = set(bpy.data.objects)
    root = link(bpy.data.objects.new("taxi", None))
    red = mat("red paint", (.52, .014, .026), .22, .22)
    silver = mat("silver roof", (.46, .49, .53), .24, .66)
    glass = mat("window glass", (.14, .20, .24), .08)
    glazing = glass.node_tree.nodes.get("Principled BSDF")
    glazing.inputs["Transmission Weight"].default_value = .82
    chrome = mat("chrome", (.72, .74, .77), .21, .91)
    rubber = mat("rubber", (.018, .018, .022), .58)
    seats = mat("interior", (.14, .085, .067), .55)
    white = mat("lamp", (.95, .85, .67), .15, emit=(1, .88, .7), strength=6 if lights_on else 0)
    amber = mat("corner lamp", (.85, .31, .025), .25, emit=(1, .39, .04), strength=3 if lights_on else 0)
    plate = mat("plate", (.88, .88, .85), .36)

    def panel(material, center, size, tilt=0):
        transform = Matrix.Rotation(tilt, 4, "Y") if tilt else None
        box(material, center, size, transform, "portable_taxi")

    panel(red, (0, 0, .62), (4.6, 1.67, .58))
    panel(red, (1.45, 0, .94), (1.61, 1.65, .15))
    panel(red, (-1.73, 0, .92), (1.1, 1.65, .12))
    panel(silver, (-.24, 0, 1.54), (1.84, 1.49, .12))
    panel(glass, (.81, 0, 1.27), (.032, 1.46, .58), -.41)
    panel(glass, (-1.25, 0, 1.27), (.032, 1.46, .58), .37)
    for sign in (-1, 1):
        panel(glass, (-.24, sign*.745, 1.25), (1.86, .024, .51))
        panel(silver, (-.28, sign*.766, 1.24), (.095, .05, .56))
        panel(silver, (.69, sign*.762, 1.24), (.05, .048, .54))
        panel(chrome, (-.24, sign*.77, 1), (1.95, .03, .033))
        panel(rubber, (0, sign*.845, .61), (4.34, .05, .07))
        panel(rubber, (.68, sign*.91, 1.14), (.18, .19, .12))
        panel(white, (2.31, sign*.62, .79), (.04, .32, .18))
        panel(amber, (2.31, sign*.78, .79), (.045, .12, .18))
        for x in (-.81,.24):
            panel(seats, (x, sign*.33, 1.04), (.38, .46, .31), -.2)
            panel(chrome, (x, sign*.844, .87), (.16, .022, .035))
    for x in (-2.29,2.29):
        panel(rubber, (x, 0, .48), (.14, 1.73, .16))
    for i in range(5):
        panel(chrome, (2.317, 0, .7+i*.038), (.035, .83, .012))
    panel(plate, (2.34, 0, .56), (.03, .39, .11))
    panel(white, (-.18, 0, 1.66), (.33, .58, .17))
    flush(bevel=.027)
    for sign in (-1, 1):
        for x in (-1.47,1.43):
            for name, radius, depth, lateral, material in (
                ("Tyre", .33, .21, .785, rubber),
                ("Alloy hub", .207, .035, .897, chrome),
            ):
                bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=radius, depth=depth,
                    location=(x, sign*lateral, .33), rotation=(math.pi/2,0,0))
                wheel = bpy.context.object
                wheel.name = name
                wheel.data.materials.append(material)
    for x, heading in ((-.355,-math.pi/2),(-.005,math.pi/2)):
        text("的士 TAXI", "NotoSansHK", .105, red, (x,0,1.66), (math.pi/2,0,heading))
    text("MK 4826", "Manrope", .076, rubber, (2.359,0,.56), (math.pi/2,0,math.pi/2))
    for ob in set(bpy.data.objects)-prior-{root}:
        ob.parent = root
    root.location = (*place[:2],0)
    root.rotation_euler.z = place[2]
    return root
