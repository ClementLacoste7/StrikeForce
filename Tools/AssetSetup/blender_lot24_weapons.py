# Strike Force - Lot 24: the pump shotgun (PA-12) and the light machine gun (MLR-46), modelled in Blender (background)
#
#   blender.exe -b --factory-startup -P Tools/AssetSetup/blender_lot24_weapons.py -- <output folder> [shotgun] [lmg]
#
# Both weapons are made like the sidearm of Lot 22: separate pieces put on the bone of the rifle of the template (whose
# own mesh is hidden), so that the first person animations, the hands and the sockets stay those of the rifle. The pieces
# are drawn in the space of that mesh, in centimeters (UE axes: Y along the barrel toward the muzzle, Z up, X to the
# right). Blender gets them with Y turned (the FBX export turns it back). The right hand closes on the pistol grip around
# Y = -5, the left hand comes under the handguard at Y = 28.5, Z = 4 (measured on the rifle of the Assault class).
#
#   shotgun  SM_SF_Shotgun_Body   receiver, barrel, magazine tube, stock, grip, sights, side saddle with four shells
#            SM_SF_Shotgun_Pump   the forend and its action bars: slides back 9 cm and returns at each pump
#            SM_SF_Shotgun_Shell  a spent 12 gauge shell (red hull, brass head), axis along Z, centered
#   lmg      SM_SF_LMG_Body       receiver, barrel, handguard, carry handle, folded bipod, skeleton stock, grip
#            SM_SF_LMG_Cover      the feed cover with the rear sight: its origin on its hinge (Y 22, Z 13.2), it opens
#                                 during the reload
#            SM_SF_LMG_Box        the box of 100 rounds and the end of the belt going up into the feed tray (the
#                                 magazine of the reload)
#
# The pieces are drawn with +X on the right of the weapon, then mirrored across its middle plane before being unwrapped:
# in the space of the rifle mesh +X is the LEFT of the weapon (the barrel along +Y looking ahead), seen on the first
# sheet where the shells of the side saddle stood on the right.
# Each weapon has one texture atlas: the pieces are unwrapped together (smart projection), then Cycles bakes five passes
# of 2048 x 2048 into <output>/<weapon>_bake/*.npy: the colour of each material, an identifier (metal, roughness, kind of
# wear), the ambient occlusion, an edge mask (bevel shader against the true normal) and the normals of rounded edges.
# Tools/AssetSetup/make_lot24_weapon_textures.py turns them into the colour, normal and ORM textures with the wear.
# SF_KIT_PREVIEW=<folder>: pictures of the assembled weapons. SF_BAKE=0: no bake (geometry and pictures only).

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot20_kit as k20  # noqa: E402
import bpy  # noqa: E402
import mathutils  # noqa: E402
import numpy as np  # noqa: E402

kit = k20.kit
PREVIEW = os.environ.get("SF_KIT_PREVIEW", "")
BAKE = os.environ.get("SF_BAKE", "1") != "0"
RES = int(os.environ.get("SF_BAKE_RES", "2048"))
S = 0.01

# material: linear colour, metallic, roughness, kind of wear (0 anodised aluminium, 1 dark steel, 2 polymer, 3 none,
# 4 brass, 5 coloured plastic, 6 fabric and painted box)
MATS = {
    "SG_Receiver": ((0.020, 0.020, 0.022), 0.35, 0.42, 0),
    "SG_Barrel": ((0.032, 0.033, 0.035), 0.75, 0.50, 1),
    "SG_Steel": ((0.11, 0.11, 0.115), 1.0, 0.34, 1),
    "SG_Polymer": ((0.040, 0.046, 0.030), 0.0, 0.64, 2),
    "SG_Rubber": ((0.014, 0.014, 0.014), 0.0, 0.88, 3),
    "SG_Dark": ((0.008, 0.008, 0.008), 0.4, 0.60, 3),
    "SG_Brass": ((0.50, 0.34, 0.11), 1.0, 0.33, 4),
    "SG_ShellRed": ((0.24, 0.022, 0.018), 0.0, 0.42, 5),
    "SG_Fiber": ((0.85, 0.20, 0.015), 0.0, 0.30, 3),
    "MG_Receiver": ((0.036, 0.037, 0.039), 0.8, 0.50, 1),
    "MG_Barrel": ((0.045, 0.044, 0.046), 0.85, 0.46, 1),
    "MG_Steel": ((0.10, 0.10, 0.105), 1.0, 0.36, 1),
    "MG_Polymer": ((0.016, 0.016, 0.018), 0.0, 0.60, 2),
    "MG_Rubber": ((0.013, 0.013, 0.013), 0.0, 0.88, 3),
    "MG_Dark": ((0.007, 0.007, 0.007), 0.4, 0.60, 3),
    "MG_Box": ((0.055, 0.060, 0.036), 0.0, 0.72, 6),
    "MG_Brass": ((0.52, 0.35, 0.12), 1.0, 0.30, 4),
    "MG_Copper": ((0.45, 0.20, 0.10), 1.0, 0.32, 4),
    "MG_Link": ((0.05, 0.05, 0.052), 0.9, 0.45, 1),
}
k20.COLORS.update({k: tuple(min(1.0, c * 2.2) for c in v[0]) for k, v in MATS.items()})


# ---------------------------------------------------------------------------------------------------------------------
# helpers in UE centimeters
# ---------------------------------------------------------------------------------------------------------------------

def P(x, y, z):
    return (x * S, -y * S, z * S)


def bx(name, x0, x1, y0, y1, z0, z1):
    return kit.box(name, x0 * S, x1 * S, -y1 * S, -y0 * S, z0 * S, z1 * S)


def side(name, profile, x0, x1):
    """A profile [(y, z)] drawn on the side of the weapon, given its thickness across X from x0 to x1"""
    n = len(profile)
    verts = [(x0 * S, -y * S, z * S) for y, z in profile] + [(x1 * S, -y * S, z * S) for y, z in profile]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return kit.mesh_object(name, verts, faces)


def cyl(name, r, p0, p1, sides=20, r1=None):
    return k20.cylinder(name, r * S, P(*p0), P(*p1), sides, None if r1 is None else r1 * S)


def ring_y(name, r0, r1, y, z, thick, x=0.0, sides=18):
    """A flat ring whose axis runs along Y (an aperture)"""
    ob = k20.ring(name, r0 * S, r1 * S, -thick * 0.5 * S, thick * 0.5 * S, sides)
    ob.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    ob.location = P(x, y, z)
    apply(ob)
    return ob


def apply(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.select_set(False)
    return ob


def bev(ob, width_cm, segments=2, angle=40.0):
    kit.bevel(ob, width_cm * S, segments, angle)
    return ob


def paint(ob, name):
    return k20.paint(ob, name)


def mirror_x(ob):
    """A copy of the piece mirrored across the middle plane of the weapon"""
    copy = ob.copy()
    copy.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    for v in copy.data.vertices:
        v.co.x = -v.co.x
    copy.data.flip_normals()
    return copy


def cut(ob, cutter):
    """Boolean difference, applied (a window in the stock)"""
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = cutter
    try:
        m.solver = "EXACT"
    except Exception:
        pass
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier="cut")
    ob.select_set(False)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return ob


def join(parts, name):
    return kit.join(list(parts), name)


def triangulate_and_shade(ob, angle=40.0):
    m = ob.modifiers.new("tri", "TRIANGULATE")
    m.quad_method = "BEAUTY"
    m.ngon_method = "BEAUTY"
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier="tri")
    for p in ob.data.polygons:
        p.use_smooth = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.mesh.set_sharpness_by_angle(angle=math.radians(angle))
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.select_set(False)


def rebase(ob, y, z):
    """Moves the origin of the piece to the point (0, y, z) of the weapon: its mesh is written around that point"""
    offset = mathutils.Vector(P(0.0, y, z))
    for v in ob.data.vertices:
        v.co -= offset


def grip(prefix, mat):
    """The pistol grip, the trigger guard and the trigger: where the right hand of the rifle animations closes"""
    parts = []
    g = side("grip", [(-8.6, 1.0), (-1.6, 1.0), (-2.2, -1.6), (-3.4, -6.5), (-4.4, -11.0), (-5.2, -11.8), (-9.6, -12.0), (-10.4, -11.2), (-9.4, -6.0), (-8.8, -1.4)],
             -1.55, 1.55)
    bev(g, 0.35, 3, 30.0)
    parts.append(paint(g, mat))
    # finger and palm texture: shallow horizontal bands on both sides
    for k in range(6):
        z = -2.6 - 1.4 * k
        band = side("gband", [(-9.3 + 0.18 * k, z), (-3.0 - 0.2 * k, z), (-3.05 - 0.2 * k, z - 0.5), (-9.35 + 0.18 * k, z - 0.5)], -1.6, 1.6)
        parts.append(paint(band, mat))
    guard = [bx("tg_b", -0.55, 0.55, -3.8, 4.6, -2.6, -2.0), bx("tg_f", -0.55, 0.55, 4.0, 4.6, -2.6, 1.0)]
    for ob in guard:
        bev(ob, 0.12, 1, 40.0)
    parts.append(paint(join(guard, "guard"), prefix + "_Receiver"))
    trigger = side("trigger", [(0.4, 1.0), (1.2, 1.0), (1.45, -0.6), (1.1, -1.9), (0.7, -1.8), (0.85, -0.6)], -0.3, 0.3)
    parts.append(paint(bev(trigger, 0.08, 1, 40.0), prefix + "_Steel"))
    return parts


def rail(name, y0, y1, z, mat, half=1.05):
    """A picatinny rail on top of a piece: its base and its teeth"""
    parts = [bev(bx(name, -half, half, y0, y1, z, z + 0.55), 0.06, 1, 40.0)]
    y = y0 + 0.35
    while y + 0.52 < y1:
        parts.append(bx(name + "_t", -half, half, y, y + 0.52, z + 0.55, z + 0.95))
        y += 1.0
    return paint(join(parts, name), mat)


# ---------------------------------------------------------------------------------------------------------------------
# PA-12, pump shotgun
# ---------------------------------------------------------------------------------------------------------------------

def shotgun_body():
    parts = []
    receiver = side("receiver", [(-8.0, 1.0), (14.0, 1.0), (14.0, 10.0), (-5.5, 10.0), (-8.0, 8.0)], -1.75, 1.75)
    parts.append(paint(bev(receiver, 0.12, 2, 40.0), "SG_Receiver"))
    # ejection port on the right, the bolt in it; the loading port under the receiver
    parts.append(paint(bx("port", 1.70, 1.80, 2.0, 9.0, 5.0, 8.4), "SG_Dark"))
    parts.append(paint(bev(bx("bolt", 1.72, 1.83, 3.0, 8.0, 5.6, 7.8), 0.03, 1, 40.0), "SG_Steel"))
    parts.append(paint(bx("lport", -1.2, 1.2, 1.0, 11.0, 0.9, 1.0), "SG_Dark"))
    parts.append(rail("rail", -3.5, 12.5, 10.0, "SG_Receiver"))
    pins = []
    for y in (0.0, 6.0):
        pins.append(cyl("pin", 0.28, (1.74, y, 3.2), (1.84, y, 3.2), 12))
        pins.append(cyl("pin", 0.28, (-1.84, y, 3.2), (-1.74, y, 3.2), 12))
    pins.append(bev(bx("safety", -0.45, 0.45, -6.8, -5.4, 10.0, 10.55), 0.08, 1, 40.0))
    pins.append(bx("release", -1.86, -1.75, 5.0, 6.4, 1.5, 2.3))
    parts.append(paint(join(pins, "pins"), "SG_Steel"))
    parts += grip("SG", "SG_Polymer")
    # stock with its butt pad, sling cup on its left
    # a thin wrist behind the receiver, the stock widening to the butt, its comb a little lower at the back
    stock = side("stock", [(-8.0, 9.6), (-20.0, 9.1), (-31.0, 8.8), (-32.6, 8.8), (-32.6, -5.4), (-31.2, -5.6), (-24.0, -2.0), (-16.0, 2.6), (-10.0, 3.6), (-8.0, 3.8)],
                 -1.85, 1.85)
    parts.append(paint(bev(stock, 0.3, 3, 30.0), "SG_Polymer"))
    # a recessed sling slot through the wrist
    parts.append(paint(side("slot", [(-15.0, 5.6), (-11.5, 6.0), (-11.5, 5.0), (-15.0, 4.6)], -1.9, 1.9), "SG_Dark"))
    pad = side("pad", [(-32.5, 9.0), (-34.4, 9.0), (-34.6, 8.2), (-34.6, -4.9), (-34.4, -5.8), (-32.5, -5.8)], -2.05, 2.05)
    parts.append(paint(bev(pad, 0.4, 3, 30.0), "SG_Rubber"))
    parts.append(paint(cyl("qd", 0.55, (-2.05, -12.0, 2.6), (-1.9, -12.0, 2.6), 14), "SG_Steel"))
    # barrel and its collar, the muzzle bore
    parts.append(paint(cyl("barrel", 1.12, (0.0, 13.5, 7.8), (0.0, 72.0, 7.8), 24), "SG_Barrel"))
    parts.append(paint(bev(cyl("collar", 1.55, (0.0, 13.8, 7.8), (0.0, 16.5, 7.8), 24), 0.1, 1, 40.0), "SG_Receiver"))
    parts.append(paint(cyl("bore", 0.92, (0.0, 71.96, 7.8), (0.0, 72.05, 7.8), 20), "SG_Dark"))
    # magazine tube, its cap and the clamp tying it to the barrel
    parts.append(paint(cyl("tube", 1.05, (0.0, 14.0, 5.0), (0.0, 62.0, 5.0), 20), "SG_Receiver"))
    cap = [bev(cyl("cap", 1.22, (0.0, 61.8, 5.0), (0.0, 64.6, 5.0), 20), 0.12, 1, 40.0), cyl("knob", 0.6, (0.0, 64.6, 5.0), (0.0, 65.3, 5.0), 14)]
    cap.append(k20.tube("swivel", [P(0.0, 63.4, 3.8), P(0.0, 63.4, 2.9), P(0.0, 64.6, 2.5), P(0.0, 65.8, 2.9), P(0.0, 65.8, 3.8)], 0.13 * S, 6))
    parts.append(paint(join(cap, "cap"), "SG_Steel"))
    clamp = side("clamp", [(59.0, 3.7), (61.4, 3.7), (61.4, 9.2), (59.0, 9.2)], -1.35, 1.35)
    parts.append(paint(bev(clamp, 0.35, 2, 40.0), "SG_Receiver"))
    parts.append(paint(join([cyl("screw", 0.3, (1.33, 60.2, 6.4), (1.42, 60.2, 6.4), 10), cyl("screw", 0.3, (-1.42, 60.2, 6.4), (-1.33, 60.2, 6.4), 10)], "screws"), "SG_Steel"))
    # front sight: a post with a fibre at the muzzle, its top on the sight line Z 11.6 (the ghost ring is its own piece)
    front = [side("front", [(67.0, 8.7), (69.9, 8.7), (69.9, 11.6), (69.2, 11.6), (68.6, 10.3)], -0.28, 0.28), cyl("fband", 1.25, (0.0, 66.8, 7.8), (0.0, 70.0, 7.8), 24)]
    parts.append(paint(join(front, "front"), "SG_Barrel"))
    parts.append(paint(cyl("fiber", 0.11, (0.0, 69.0, 11.35), (0.0, 69.92, 11.35), 8), "SG_Fiber"))
    # side saddle on the left of the receiver: four shells, brass down, an elastic band across them
    parts.append(paint(bev(bx("saddle", -2.15, -1.75, -1.2, 10.6, 2.6, 8.9), 0.06, 1, 40.0), "SG_Receiver"))
    hulls, heads = [], []
    for y in (0.3, 3.0, 5.7, 8.4):
        hulls.append(cyl("hull", 1.08, (-3.35, y, 3.4), (-3.35, y, 9.6), 16))
        heads.append(cyl("head", 1.15, (-3.35, y, 2.45), (-3.35, y, 3.4), 16))
        heads.append(cyl("rim", 1.25, (-3.35, y, 2.2), (-3.35, y, 2.45), 16))
    parts.append(paint(join(hulls, "hulls"), "SG_ShellRed"))
    parts.append(paint(join(heads, "heads"), "SG_Brass"))
    parts.append(paint(bx("band", -4.55, -2.15, -1.3, 10.7, 5.6, 6.5), "SG_Rubber"))
    return join(parts, "SM_SF_Shotgun_Body")


def shotgun_rear():
    """The ghost ring at the rear of the rail, its aperture on the sight line Z 11.6: folded away under a reflex sight,
    which goes on the front of the rail (seen from 14 cm behind the ghost ring, a sight on the rear filled the view)"""
    rear = [bev(bx("gr_base", -1.25, 1.25, -3.0, 0.0, 10.95, 11.35), 0.08, 1, 40.0)]
    for x0, x1 in ((0.75, 1.2), (-1.2, -0.75)):
        rear.append(bev(bx("ear", x0, x1, -2.4, -0.4, 11.35, 12.9), 0.08, 1, 40.0))
    rear.append(bx("gr_post", -0.2, 0.2, -1.7, -1.3, 11.2, 11.4))
    rear.append(ring_y("ring", 0.22, 0.45, -1.5, 11.6, 0.5))
    return paint(join(rear, "SM_SF_Shotgun_RearSight"), "SG_Steel")


def shotgun_pump():
    parts = []
    forend = side("forend", [(19.6, 4.0), (20.4, 3.4), (36.6, 3.4), (37.4, 4.0), (37.4, 6.55), (19.6, 6.55)], -2.3, 2.3)
    parts.append(paint(bev(forend, 0.4, 3, 30.0), "SG_Polymer"))
    for k in range(7):
        y = 22.0 + 2.0 * k
        rib = side("rib", [(y, 3.25), (y + 0.7, 3.25), (y + 0.7, 6.45), (y, 6.45)], -2.42, 2.42)
        parts.append(paint(bev(rib, 0.12, 1, 40.0), "SG_Polymer"))
    bars = [bx("bar", 0.9, 1.2, 13.0, 20.0, 4.3, 5.1), bx("bar", -1.2, -0.9, 13.0, 20.0, 4.3, 5.1), cyl("sleeve", 1.15, (0.0, 19.0, 5.0), (0.0, 19.7, 5.0), 20)]
    parts.append(paint(join(bars, "bars"), "SG_Steel"))
    return join(parts, "SM_SF_Shotgun_Pump")


def shotgun_shell():
    parts = []
    head = [cyl("rim", 1.26, (0.0, 0.0, -3.5), (0.0, 0.0, -3.3), 18), cyl("head", 1.17, (0.0, 0.0, -3.3), (0.0, 0.0, -2.2), 18)]
    parts.append(paint(join(head, "head"), "SG_Brass"))
    hull = [cyl("hull", 1.1, (0.0, 0.0, -2.2), (0.0, 0.0, 3.35), 18), cyl("crimp", 0.95, (0.0, 0.0, 3.35), (0.0, 0.0, 3.5), 18)]
    parts.append(paint(join(hull, "hull"), "SG_ShellRed"))
    return join(parts, "SM_SF_Shotgun_Shell")


# ---------------------------------------------------------------------------------------------------------------------
# MLR-46, light machine gun
# ---------------------------------------------------------------------------------------------------------------------

def lmg_body():
    parts = []
    receiver = side("receiver", [(-8.5, 0.5), (26.0, 0.5), (26.0, 12.0), (-6.0, 12.0), (-8.5, 10.0)], -2.6, 2.6)
    parts.append(paint(bev(receiver, 0.15, 2, 40.0), "MG_Receiver"))
    # stamped ribs, the feed tray opening on the left, the ejection port low on the right
    ribs = []
    for x0, x1 in ((2.58, 2.74), (-2.74, -2.58)):
        ribs.append(bev(bx("rib", x0, x1, -3.0, 23.0, 2.6, 3.4), 0.05, 1, 40.0))
    parts.append(paint(join(ribs, "ribs"), "MG_Receiver"))
    parts.append(paint(bx("feed", -2.70, -2.58, 6.0, 14.0, 7.5, 11.0), "MG_Dark"))
    parts.append(paint(bx("eport", 2.58, 2.70, 4.0, 12.0, 1.4, 4.0), "MG_Dark"))
    steel = [bev(bx("handle", 2.6, 4.4, 15.0, 16.6, 6.3, 7.5), 0.1, 1, 40.0), cyl("knob", 0.45, (4.4, 15.8, 6.9), (5.2, 15.8, 6.9), 12)]
    for y in (-3.0, 18.0):
        steel.append(cyl("pin", 0.32, (2.6, y, 5.0), (2.72, y, 5.0), 12))
        steel.append(cyl("pin", 0.32, (-2.72, y, 5.0), (-2.6, y, 5.0), 12))
    parts.append(paint(join(steel, "steel"), "MG_Steel"))
    parts += grip("MG", "MG_Polymer")
    # handguard with its vents
    hg = side("handguard", [(25.5, 3.4), (44.5, 3.4), (45.5, 4.4), (45.5, 11.2), (25.5, 11.2)], -2.9, 2.9)
    parts.append(paint(bev(hg, 0.35, 3, 30.0), "MG_Polymer"))
    # a riser with a short rail on the top of the handguard: the reflex sight goes there, 40 cm ahead of the eye
    parts.append(paint(bev(bx("riser", -1.15, 1.15, 27.5, 36.0, 11.2, 11.4), 0.06, 1, 40.0), "MG_Polymer"))
    parts.append(rail("hg_rail", 27.5, 36.0, 11.4, "MG_Receiver", 1.05))
    vents = []
    for y in (28.0, 31.5, 35.0, 38.5, 42.0):
        vents.append(bx("vent", 2.86, 2.96, y, y + 2.4, 7.0, 8.8))
        vents.append(bx("vent", -2.96, -2.86, y, y + 2.4, 7.0, 8.8))
    parts.append(paint(join(vents, "vents"), "MG_Dark"))
    # barrel, gas block, flash hider with its slots and its bore
    parts.append(paint(cyl("barrel", 1.35, (0.0, 25.0, 8.6), (0.0, 74.0, 8.6), 24), "MG_Barrel"))
    parts.append(paint(bev(bx("gas", -1.5, 1.5, 46.0, 50.0, 5.0, 10.2), 0.2, 2, 40.0), "MG_Receiver"))
    parts.append(paint(cyl("gastube", 0.7, (0.0, 45.0, 6.0), (0.0, 46.2, 6.0), 14), "MG_Steel"))
    parts.append(paint(bev(cyl("hider", 1.6, (0.0, 73.5, 8.6), (0.0, 80.0, 8.6), 20), 0.1, 1, 40.0), "MG_Steel"))
    slots = [bx("slot", -0.3, 0.3, 75.0, 79.2, 10.0, 10.25), bx("slot", -0.3, 0.3, 75.0, 79.2, 6.95, 7.2),
             bx("slot", 1.45, 1.66, 75.0, 79.2, 8.3, 8.9), bx("slot", -1.66, -1.45, 75.0, 79.2, 8.3, 8.9), cyl("bore", 0.5, (0.0, 79.98, 8.6), (0.0, 80.05, 8.6), 14)]
    parts.append(paint(join(slots, "slots"), "MG_Dark"))
    # carry handle folded to the left on its clamp
    parts.append(paint(bev(cyl("hclamp", 1.7, (0.0, 50.0, 8.6), (0.0, 53.0, 8.6), 24), 0.1, 1, 40.0), "MG_Receiver"))
    handle = k20.tube("carry", [P(-1.6, 50.6, 8.8), P(-4.6, 50.6, 9.2), P(-5.6, 53.5, 9.4), P(-4.6, 56.4, 9.2), P(-1.6, 56.4, 8.8)], 0.55 * S, 10)
    parts.append(paint(handle, "MG_Polymer"))
    # front sight tower, its top on the sight line Z 15.4
    front = [side("fs", [(68.5, 9.5), (71.5, 9.5), (71.5, 15.4), (70.6, 15.4), (69.6, 12.8)], -0.32, 0.32), cyl("fsband", 1.6, (0.0, 68.3, 8.6), (0.0, 71.8, 8.6), 24)]
    for x0, x1 in ((0.75, 1.15), (-1.15, -0.75)):
        front.append(bx("fsear", x0, x1, 69.0, 71.4, 9.5, 15.6))
    parts.append(paint(join(front, "front"), "MG_Barrel"))
    # bipod folded forward under the barrel
    bip = [bev(cyl("bclamp", 1.65, (0.0, 57.0, 8.6), (0.0, 60.0, 8.6), 24), 0.1, 1, 40.0)]
    for sx in (1.0, -1.0):
        bip.append(cyl("leg", 0.45, (sx * 1.2, 58.6, 7.0), (sx * 1.2, 72.4, 6.5), 12))
        bip.append(cyl("legin", 0.34, (sx * 1.2, 66.0, 6.75), (sx * 1.2, 73.4, 6.45), 10))
        bip.append(bev(bx("foot", sx * 0.7 if sx > 0 else -1.7, 1.7 if sx > 0 else -0.7, 72.6, 74.0, 5.9, 7.1), 0.1, 1, 40.0))
    parts.append(paint(join(bip, "bipod"), "MG_Steel"))
    # skeleton stock with its window, the butt plate
    stock = side("stock", [(-8.5, 10.6), (-34.0, 9.6), (-36.0, 9.6), (-36.0, -5.6), (-34.0, -5.6), (-22.0, -1.4), (-14.0, 1.0), (-8.5, 1.6)], -2.0, 2.0)
    window = side("window", [(-31.0, 6.8), (-16.0, 7.6), (-16.5, 3.2), (-31.0, -0.8)], -3.0, 3.0)
    stock = cut(stock, window)
    parts.append(paint(bev(stock, 0.3, 3, 30.0), "MG_Polymer"))
    pad = side("pad", [(-35.9, 9.8), (-37.8, 9.8), (-38.0, 9.0), (-38.0, -5.0), (-37.8, -5.8), (-35.9, -5.8)], -2.2, 2.2)
    parts.append(paint(bev(pad, 0.4, 3, 30.0), "MG_Rubber"))
    return join(parts, "SM_SF_LMG_Body")


def lmg_cover():
    parts = []
    cover = side("cover", [(1.0, 12.0), (22.5, 12.0), (22.5, 13.6), (21.0, 14.4), (3.0, 14.4), (1.0, 13.4)], -2.55, 2.55)
    parts.append(paint(bev(cover, 0.15, 2, 40.0), "MG_Receiver"))
    # pressed ribs along the cover
    ribs = [bev(bx("crib", x0, x0 + 0.6, 6.5, 19.5, 14.4, 14.7), 0.05, 1, 40.0) for x0 in (-1.8, 1.2)]
    parts.append(paint(join(ribs, "cribs"), "MG_Receiver"))
    steel = [bev(bx("latch", -1.0, 1.0, 0.2, 1.6, 12.6, 14.0), 0.08, 1, 40.0), cyl("hinge", 0.45, (-2.6, 22.0, 13.2), (2.6, 22.0, 13.2), 14)]
    parts.append(paint(join(steel, "steel"), "MG_Steel"))
    ob = join(parts, "SM_SF_LMG_Cover")
    return ob


def lmg_rear():
    """The rear sight on the cover (base, ears, aperture on the sight line Z 15.4): its own piece, turned with the cover
    and folded away under a reflex sight (its ears would stand in the window of a sight on the handguard)"""
    steel = [bev(bx("rs_base", -1.0, 1.0, 2.5, 6.5, 14.4, 14.85), 0.06, 1, 40.0)]
    for x0, x1 in ((0.55, 0.95), (-0.95, -0.55)):
        steel.append(bx("rs_ear", x0, x1, 3.2, 6.0, 14.85, 16.2))
    steel.append(ring_y("aperture", 0.2, 0.4, 4.6, 15.4, 0.45))
    steel.append(bx("rs_post", -0.18, 0.18, 4.4, 4.8, 14.85, 15.05))
    return paint(join(steel, "SM_SF_LMG_RearSight"), "MG_Steel")


def lmg_box():
    parts = []
    box = side("box", [(3.0, -12.0), (17.0, -12.0), (17.0, 1.0), (3.0, 1.0)], -5.5, 1.8)
    parts.append(paint(bev(box, 0.6, 3, 30.0), "MG_Box"))
    lid = side("lid", [(2.8, 0.4), (17.2, 0.4), (17.2, 1.5), (2.8, 1.5)], -5.65, 1.95)
    parts.append(paint(bev(lid, 0.25, 2, 30.0), "MG_Box"))
    dark = [bx("strap", -5.62, 1.92, 9.4, 10.6, -12.1, 1.55), bx("latch", 1.8, 2.1, 7.0, 13.0, -2.0, 0.2)]
    parts.append(paint(join(dark, "straps"), "MG_Dark"))
    # the end of the belt: nine rounds up the left side into the feed tray, their links
    cases, bullets, links = [], [], []
    for k in range(9):
        z = 1.9 + 0.95 * k
        cases.append(cyl("case", 0.48, (-3.4, 7.2, z), (-3.4, 11.6, z), 12, 0.46))
        cases.append(cyl("neck", 0.46, (-3.4, 11.6, z), (-3.4, 12.0, z), 12, 0.3))
        bullets.append(cyl("bullet", 0.29, (-3.4, 12.0, z), (-3.4, 14.0, z), 10, 0.05))
        links.append(bx("link", -3.95, -2.85, 8.1, 9.3, z - 0.5, z + 0.5))
    parts.append(paint(join(cases, "cases"), "MG_Brass"))
    parts.append(paint(join(bullets, "bullets"), "MG_Copper"))
    parts.append(paint(join(links, "links"), "MG_Link"))
    return join(parts, "SM_SF_LMG_Box")


WEAPONS = {
    "shotgun": {"prefix": "SG", "atlas": "Shotgun", "pieces": [shotgun_body, shotgun_pump, shotgun_shell, shotgun_rear], "rebase": {}},
    "lmg": {"prefix": "MG", "atlas": "LMG", "pieces": [lmg_body, lmg_cover, lmg_box, lmg_rear],
            "rebase": {"SM_SF_LMG_Cover": (22.0, 13.2), "SM_SF_LMG_RearSight": (22.0, 13.2)}},
}


# ---------------------------------------------------------------------------------------------------------------------
# atlas, bake, export
# ---------------------------------------------------------------------------------------------------------------------

def unwrap(pieces):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in pieces:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.004, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    except Exception as e:
        print("pack_islands:", e)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")


def materials_of(pieces):
    names = []
    for ob in pieces:
        for slot in ob.material_slots:
            if slot.material and slot.material.name not in names:
                names.append(slot.material.name)
    return [bpy.data.materials[n] for n in names]


def node_setup(mat, mode, image):
    try:
        mat.use_nodes = True
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    nt.nodes.active = tex
    tex.select = True
    color, metal, rough, kind = MATS.get(mat.name, ((0.5, 0.5, 0.5), 0.0, 0.5, 3))
    if mode in ("color", "id", "edge"):
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.0
        if mode == "color":
            em.inputs["Color"].default_value = tuple(color) + (1.0,)
        elif mode == "id":
            em.inputs["Color"].default_value = (metal, rough, kind / 8.0, 1.0)
        else:
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            bevel = nt.nodes.new("ShaderNodeBevel")
            bevel.samples = 12
            bevel.inputs["Radius"].default_value = 0.0018
            dot = nt.nodes.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            nt.links.new(bevel.outputs["Normal"], dot.inputs[0])
            nt.links.new(geo.outputs["Normal"], dot.inputs[1])
            sub = nt.nodes.new("ShaderNodeMath")
            sub.operation = "SUBTRACT"
            sub.inputs[0].default_value = 1.0
            nt.links.new(dot.outputs["Value"], sub.inputs[1])
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.use_clamp = True
            mul.inputs[1].default_value = 14.0
            nt.links.new(sub.outputs["Value"], mul.inputs[0])
            nt.links.new(mul.outputs["Value"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    else:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1.0)
        if mode == "normal":
            bevel = nt.nodes.new("ShaderNodeBevel")
            bevel.samples = 12
            bevel.inputs["Radius"].default_value = 0.0012
            nt.links.new(bevel.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def bake(pieces, folder):
    os.makedirs(folder, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    try:
        scene.cycles.use_denoising = False
    except Exception:
        pass
    if scene.world is None:
        scene.world = bpy.data.worlds.new("bake_world")
    try:
        scene.world.light_settings.distance = 0.03
    except Exception as e:
        print("ao distance:", e)
    scene.render.bake.margin = 10
    mats = materials_of(pieces)
    passes = [("color", "EMIT", 1), ("id", "EMIT", 1), ("edge", "EMIT", 24), ("ao", "AO", 96), ("normal", "NORMAL", 16)]
    for (mode, kind, samples) in passes:
        image = bpy.data.images.new("bake_" + mode, RES, RES, alpha=False, float_buffer=True)
        try:
            image.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        for m in mats:
            node_setup(m, mode, image)
        scene.cycles.samples = samples
        bpy.ops.object.select_all(action="DESELECT")
        for ob in pieces:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = pieces[0]
        args = {"type": kind, "margin": 10, "use_clear": True}
        if kind == "NORMAL":
            args.update({"normal_space": "TANGENT", "normal_r": "POS_X", "normal_g": "POS_Y", "normal_b": "POS_Z"})
        bpy.ops.object.bake(**args)
        pixels = np.empty(RES * RES * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        np.save(os.path.join(folder, mode + ".npy"), pixels.reshape(RES, RES, 4)[::-1, :, :3].astype(np.float16))
        print("BAKED", mode, "into", folder)
        bpy.data.images.remove(image)
    with open(os.path.join(folder, "materials.json"), "w") as fh:
        json.dump({m.name: MATS[m.name] for m in mats if m.name in MATS}, fh, indent=1)


def render(pieces, name):
    if not PREVIEW:
        return
    os.makedirs(PREVIEW, exist_ok=True)
    for m in bpy.data.materials:
        m.diffuse_color = k20.COLORS.get(m.name, (0.6, 0.6, 0.6)) + (1.0,)
        spec = MATS.get(m.name)
        m.metallic = spec[1] if spec else 0.0
        m.roughness = spec[2] if spec else 0.5
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.show_specular_highlight = True
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 700
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.45, 0.45, 0.45)
    shown = [ob for ob in pieces if not ob.name.endswith("_Shell")]
    lo = [min((ob.matrix_world @ v.co)[i] for ob in shown for v in ob.data.vertices) for i in range(3)]
    hi = [max((ob.matrix_world @ v.co)[i] for ob in shown for v in ob.data.vertices) for i in range(3)]
    center = mathutils.Vector([(lo[i] + hi[i]) * 0.5 for i in range(3)])
    size = max(hi[i] - lo[i] for i in range(3))
    views = (((1.0, 0.0, 0.0), 1.3), ((-1.0, 0.0, 0.0), 1.3), ((0.6, -0.55, 0.45), 1.2), ((-0.5, 0.7, 0.4), 1.2), ((-0.25, 0.9, 0.25), 0.55))
    for index, (direction, scale) in enumerate(views):
        data = bpy.data.cameras.new("cam")
        data.lens = 85.0
        data.clip_start = 0.005
        cam = bpy.data.objects.new("cam", data)
        scene.collection.objects.link(cam)
        target = center if index < 4 else mathutils.Vector(P(0.0, -2.0, 9.0))
        cam.location = target + mathutils.Vector(direction).normalized() * size * scale * 2.1
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        scene.render.filepath = os.path.join(PREVIEW, "%s_%d.png" % (name, index))
        bpy.ops.render.render(write_still=True)


def silhouette(pieces, key, out):
    """The triangles of the weapon seen from its side, in UE cm (Y along the barrel, Z up), for its icon of the HUD
    (make_lot24_weapon_textures.py draws it)"""
    tris = []
    for ob in pieces:
        if ob.name.endswith("_Shell"):
            continue
        verts = [ob.matrix_world @ v.co for v in ob.data.vertices]
        for poly in ob.data.polygons:
            idx = list(poly.vertices)
            for k in range(1, len(idx) - 1):
                tris.append([[round(-verts[i].y / S, 3), round(verts[i].z / S, 3)] for i in (idx[0], idx[k], idx[k + 1])])
    with open(os.path.join(out, key + "_silhouette.json"), "w") as fh:
        json.dump(tris, fh)
    print("SILHOUETTE", key, len(tris), "triangles")


def mirror_pieces(pieces):
    """Drawn with +X on the right of the weapon; the rifle mesh has its left on +X"""
    for ob in pieces:
        for v in ob.data.vertices:
            v.co.x = -v.co.x
        ob.data.flip_normals()
        ob.data.update()


def build(key, out):
    spec = WEAPONS[key]
    kit.reset()
    pieces = [fn() for fn in spec["pieces"]]
    mirror_pieces(pieces)
    for ob in pieces:
        triangulate_and_shade(ob)
    silhouette(pieces, key, out)
    render(pieces, key)
    unwrap(pieces)
    if BAKE:
        bake(pieces, os.path.join(out, key + "_bake"))
    # one material per piece, the atlas of the weapon (its textures are made from the bake)
    atlas = bpy.data.materials.new("M_SF_" + spec["atlas"])
    for ob in pieces:
        ob.data.materials.clear()
        ob.data.materials.append(atlas)
        if ob.name in spec["rebase"]:
            rebase(ob, *spec["rebase"][ob.name])
    for ob in pieces:
        kit.export(ob.name, [ob])
        print("built", ob.name)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot24_weapons.py -- <output folder> [shotgun] [lmg]")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    for key in (args[1:] or list(WEAPONS)):
        build(key, kit.OUT)


if __name__ == "__main__":
    main()
