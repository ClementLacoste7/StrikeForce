"""
Lot 8.2: first person pistol reload of Strike Force, keyframed for the first person view. Rerunnable.

Run with the Unreal Python API (editor closed, after compiling the C++ module):
    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="Tools/AssetSetup/create_fp_pistol_reload.py"
Preview without Unreal (Python 3 + Pillow): a contact sheet of the animation as seen through the first person camera,
with the arm checks:
    python Tools/AssetSetup/create_fp_pistol_reload.py --preview sheet.png

What it makes, in /Game/Variant_Shooter/Anims/FirstPerson/Pistol:
- A_FP_Pistol_Reload (SK_Mannequin, 2 s, 30 fps): the arms. The first and last frames are the pistol hold of the game;
- A_FP_Pistol_Reload_Weapon (SK_Pistol): the magazine out and falling, the new magazine in the left hand then in the grip;
then it sets DA_FP_Pistol (Reload, Reload View) and BP_ShooterWeapon_Pistol (Reload Weapon Animation, no more
MM_Pistol_Reload, reload sounds at the moments of the animation).

How the animation is made: key poses, as an animator blocks them, on the skeleton of the game.
- The pistol (right hand) is keyed in the view: moved and turned around its grip;
- the left hand is keyed relative to the pistol when it touches it (grip, magazine) and in the view when it is
  free (down to the belt, under the screen), with the elbow direction;
- the fingers blend between hand poses: the hold of the game and three poses of the Manny motion capture of the pistol
  reload (open hand, hand holding the magazine), the right thumb presses the magazine release;
- the arms are solved by two bone IK, the forearm twist is spread over the twist bones.
Positions follow cubic curves through the keys, rotations are blended between keys with an ease.
No slide manipulation: an overhand rack brings the left forearm across the view, which the first person view must avoid.
The magazine of the template pistol is short (6.7 cm, its bone at the bottom of the grip): the drop and the insertion are
brief and partly covered by the hands.
The asset is an ordinary animation sequence: it can be opened, previewed and edited in Unreal (Sequencer, Control Rig).
The keys are the CHOREOGRAPHY tables below; data/fp_pistol_reload_source.json holds the hold pose captured in game.
"""
import json
import math
import os
import sys

try:
    import unreal
except ImportError:
    unreal = None

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "data", "fp_pistol_reload_source.json")

FPS = 30
LENGTH = 2.0
NUM_KEYS = int(round(LENGTH * FPS)) + 1

OUT = "/Game/Variant_Shooter/Anims/FirstPerson/Pistol"
ARMS_ASSET = "A_FP_Pistol_Reload"
WEAPON_ASSET = "A_FP_Pistol_Reload_Weapon"
SKELETON = "/Game/Characters/Mannequins/Meshes/SK_Mannequin"
ARMS_PREVIEW_MESH = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
WEAPON_SKELETON = "/Game/Weapons/Pistol/Meshes/SK_Pistol"
WEAPON_PREVIEW_MESH = "/Game/Weapons/Pistol/Meshes/SKM_Pistol"
ANIM_SET = OUT + "/DA_FP_Pistol"
PISTOL_BP = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_Pistol"

# ---------------------------------------------------------------------------------------------------------------------
# Math, with the conventions of Unreal: A * B applies A then B; quaternions (x, y, z, w)
# ---------------------------------------------------------------------------------------------------------------------


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def qinv(q):
    return (-q[0], -q[1], -q[2], q[3])


def qnorm(q):
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / n for c in q)


def qrot(q, v):
    x, y, z, w = q
    tx = 2 * (y * v[2] - z * v[1])
    ty = 2 * (z * v[0] - x * v[2])
    tz = 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx))


def qaxis(axis, degrees):
    half = math.radians(degrees) * 0.5
    n = vnorm(axis)
    s = math.sin(half)
    return (n[0] * s, n[1] * s, n[2] * s, math.cos(half))


def qslerp(a, b, t):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b = tuple(-c for c in b)
        d = -d
    if d > 0.9995:
        return qnorm(tuple(x + (y - x) * t for x, y in zip(a, b)))
    th = math.acos(max(-1.0, min(1.0, d)))
    s = math.sin(th)
    wa = math.sin((1 - t) * th) / s
    wb = math.sin(t * th) / s
    return tuple(wa * x + wb * y for x, y in zip(a, b))


def qbetween(u, v):
    u = vnorm(u)
    v = vnorm(v)
    d = vdot(u, v)
    if d < -0.999999:
        axis = vcross((1, 0, 0), u)
        if vlen(axis) < 1e-6:
            axis = vcross((0, 1, 0), u)
        return qaxis(axis, 180)
    c = vcross(u, v)
    return qnorm((c[0], c[1], c[2], 1 + d))


def qangle(a, b):
    d = abs(sum(x * y for x, y in zip(a, b)))
    return math.degrees(2 * math.acos(min(1.0, d)))


def qfrom_axes(x, z):
    """Rotation whose X axis is x and whose Z axis is as close as possible to z (FRotationMatrix::MakeFromXZ)"""
    x = vnorm(x)
    y = vnorm(vcross(z, x))
    z = vcross(x, y)
    m = [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]]
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        return qnorm(((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s))
    if m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        return qnorm((0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s))
    if m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        return qnorm(((m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s))
    s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
    return qnorm(((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s))


def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vmul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def vlen(a):
    return math.sqrt(vdot(a, a))


def vnorm(a):
    n = vlen(a) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def vlerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def smooth(x):
    """Ease in and out (smootherstep)"""
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6 - 15) + 10)


class Xf(object):
    """Rigid transform: rotation q then translation t"""
    __slots__ = ("q", "t", "s")

    def __init__(self, q=(0, 0, 0, 1), t=(0, 0, 0), s=(1, 1, 1)):
        self.q = tuple(q)
        self.t = tuple(t)
        self.s = tuple(s)

    @staticmethod
    def j(d):
        return Xf(d["q"], d["t"])

    def __mul__(self, o):
        return Xf(qnorm(qmul(o.q, self.q)), vadd(qrot(o.q, self.t), o.t), self.s)

    def inv(self):
        qi = qinv(self.q)
        return Xf(qi, vmul(qrot(qi, self.t), -1))

    def rel(self, o):
        return self * o.inv()

    def pt(self, p):
        return vadd(qrot(self.q, p), self.t)

    def vec(self, v):
        return qrot(self.q, v)

    def ipt(self, p):
        return qrot(qinv(self.q), vsub(p, self.t))

    def ivec(self, v):
        return qrot(qinv(self.q), v)


def xlerp(a, b, t):
    return Xf(qslerp(a.q, b.q, t), vlerp(a.t, b.t, t))


def translate(v):
    return Xf((0, 0, 0, 1), v)


def rotate(q):
    return Xf(q, (0, 0, 0))


# ---------------------------------------------------------------------------------------------------------------------
# Choreography. View space: X forward, Y right, Z up (cm, degrees). Gun space: the pistol mesh, Y forward (muzzle),
# Z up, X to its left. Times in seconds over the 2 s of the reload.
# ---------------------------------------------------------------------------------------------------------------------

# Pistol, moved in the view around its grip: (time, (forward, right, up) cm, (cant, pitch up, yaw in) degrees).
# Cant turns the top of the slide to the right: the grip comes toward the left hand. Yaw in turns the muzzle to the left
GUN_KEYS = [
    (0.00, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    (0.20, (-6.0, -6.0, 2.5), (26.0, 22.0, 12.0)),       # pistol brought in, muzzle up and turned: the magazine well
                                                         # faces the left hand and the camera. Thumb on the release
    (0.36, (-7.0, -7.0, 3.5), (30.0, 27.0, 14.0)),       # magazine falls out
    (0.70, (-7.0, -7.0, 3.0), (30.0, 27.0, 14.0)),
    (0.98, (-8.0, -7.5, 4.0), (32.0, 29.0, 15.0)),       # magazine well presented to the new magazine
    (1.16, (-8.0, -7.5, 4.0), (31.0, 28.0, 15.0)),       # magazine seated
    (1.22, (-8.0, -7.5, 5.3), (30.0, 23.0, 15.0)),       # palm slap: the pistol gives a little
    (1.36, (-4.0, -4.0, 3.0), (14.0, 10.0, 7.0)),
    (1.58, (0.4, 0.3, -0.6), (-2.0, -1.5, -0.5)),        # back to the hold, a small overshoot
    (1.78, (0.0, 0.0, 0.0), (0.3, 0.2, 0.0)),
    (2.00, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
]

# Magazine
THUMB_PRESS = [(0.00, 0.0), (0.12, 0.0), (0.19, 1.0), (0.30, 0.0), (2.00, 0.0)]  # right thumb on the release
MAG_OUT_START = 0.20      # the magazine starts to slide out
MAG_OUT_END = 0.30        # free of the grip
MAG_OUT_DISTANCE = 8.0    # cm along the grip at MAG_OUT_END
MAG_HIDE = 0.50           # out of the view, under the screen
MAG_GRAB = 0.54           # the new magazine is in the left hand (at the belt, out of the view)
MAG_ALIGN = 0.92          # under the magazine well, in line with it
MAG_ALIGN_DISTANCE = 10.0 # cm below its seat
MAG_SEAT = 1.16           # seated
MAG_PUSH_END = 1.22       # end of the palm slap

# Left hand keys. Spaces: "grip" (the hold of the game, plus an offset in gun space), "gun" (position in gun space),
# "view" (position in the view), "mag" (holding the magazine, computed from it).
# rot: None (blend between the neighbouring keys) or "belt" (reaching the magazine pouch)
LEFT_KEYS = [
    dict(t=0.00, space="grip", offset=(0.0, 0.0, 0.0)),
    dict(t=0.12, space="grip", offset=(2.5, 0.0, -2.5)),
    dict(t=0.28, space="view", pos=(30.0, -6.0, -36.0), rot=None),
    dict(t=0.46, space="view", pos=(12.0, -15.0, -55.0), rot="belt"),
    dict(t=0.58, space="view", pos=(11.0, -15.0, -58.0), rot="belt"),
    dict(t=0.76, space="view", pos=(30.0, -4.0, -38.0), rot=None),
    dict(t=MAG_ALIGN, space="mag"),
    dict(t=MAG_SEAT, space="mag"),
    dict(t=MAG_PUSH_END, space="mag"),
    dict(t=1.34, space="grip", offset=(4.0, 0.0, -6.0)),
    dict(t=1.52, space="grip", offset=(1.5, 0.0, -1.5)),
    dict(t=1.66, space="grip", offset=(0.0, 0.0, 0.0)),
    dict(t=2.00, space="grip", offset=(0.0, 0.0, 0.0)),
]

# Hand orientations, (fingers, palm) directions. Belt: view space; magazine: gun space
BELT_HAND = ((0.15, 0.1, -1.0), (-1.0, 0.25, 0.0))         # fingers down, palm toward the body
MAG_HAND = ((0.0, 0.93, -0.36), (0.0, 0.36, 0.93))         # fingers forward, palm under the magazine (its axis)

# Left elbow: direction from the middle of the arm, view space. None: the hold of the game
LEFT_ELBOW = [
    (0.00, None), (0.12, None),
    (0.28, (0.0, -0.7, -0.7)),
    (0.46, (-0.4, -1.0, -0.1)),
    (0.58, (-0.4, -1.0, -0.1)),
    (0.76, (-0.2, -0.8, -0.6)),
    (MAG_ALIGN, (0.0, -0.6, -1.0)),
    (MAG_PUSH_END, (0.0, -0.6, -1.0)),
    (1.52, None), (2.00, None),
]

# Left fingers: weights of the hand poses. grip: the hold of the game; open, carry: motion capture frames
FINGER_POSES = {"open": 13, "carry": 27}
LEFT_FINGERS = [
    (0.00, {"grip": 1}),
    (0.10, {"grip": 0.6, "open": 0.4}),
    (0.26, {"open": 1}),
    (0.48, {"open": 1}),
    (MAG_GRAB, {"carry": 1}),
    (MAG_SEAT, {"carry": 1}),
    (MAG_PUSH_END, {"open": 0.5, "carry": 0.5}),
    (1.34, {"open": 1}),
    (1.52, {"grip": 0.5, "open": 0.5}),
    (1.66, {"grip": 1}),
    (2.00, {"grip": 1}),
]

# ---------------------------------------------------------------------------------------------------------------------
# Curves
# ---------------------------------------------------------------------------------------------------------------------


def hermite(keys, t, values):
    """Cubic curve through the keys (Catmull-Rom tangents, flat at the first and last keys). values(i) -> tuple"""
    if t <= keys[0]:
        return values(0)
    if t >= keys[-1]:
        return values(len(keys) - 1)
    i = max(k for k in range(len(keys) - 1) if keys[k] <= t)
    t0, t1 = keys[i], keys[i + 1]
    u = (t - t0) / (t1 - t0)
    p0, p1 = values(i), values(i + 1)

    def tangent(k):
        if k <= 0 or k >= len(keys) - 1:
            return tuple(0.0 for _ in p0)
        a, b = values(k - 1), values(k + 1)
        # flat at a held pose: no drift through a pause
        if all(abs(x - y) < 1e-6 for x, y in zip(values(k), a)) or all(abs(x - y) < 1e-6 for x, y in zip(values(k), b)):
            return tuple(0.0 for _ in p0)
        return tuple((y - x) / (keys[k + 1] - keys[k - 1]) for x, y in zip(a, b))

    m0 = tuple(x * (t1 - t0) for x in tangent(i))
    m1 = tuple(x * (t1 - t0) for x in tangent(i + 1))
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1
    h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2
    h11 = u ** 3 - u ** 2
    return tuple(h00 * a + h10 * b + h01 * c + h11 * d for a, b, c, d in zip(p0, m0, p1, m1))


def segment(times, t):
    """Index of the key segment containing t and the eased fraction"""
    if t <= times[0]:
        return 0, 0.0
    if t >= times[-1]:
        return len(times) - 2, 1.0
    i = max(k for k in range(len(times) - 1) if times[k] <= t)
    return i, smooth((t - times[i]) / (times[i + 1] - times[i]))


def linear_track(keys, t):
    times = [k[0] for k in keys]
    i, u = segment(times, t)
    return keys[i][1] + (keys[i + 1][1] - keys[i][1]) * u


# ---------------------------------------------------------------------------------------------------------------------
# Bake
# ---------------------------------------------------------------------------------------------------------------------


class Rig(object):
    def __init__(self, src):
        self.src = src
        self.bones = src["bones"]
        self.parents = dict(zip(self.bones, src["parents"]))
        self.base_local = {b: Xf.j(src["local"][i]) for i, b in enumerate(self.bones)}
        self.base_cs = self.fk(self.base_local)
        self.cam = Xf.j(src["camera"])
        self.socket = Xf.j(src["weapon_socket"])
        self.gun0 = self.socket * self.base_cs["hand_r"]
        self.pivot = self.cam.ipt(self.gun0.t)

        wb = src["weapon_bones"]
        self.wbones = list(wb.keys())
        self.wparents = {k: v["parent"] for k, v in wb.items()}
        self.wlocal = {k: Xf.j(v["local"]) for k, v in wb.items()}
        self.wcs = self.fk(self.wlocal, self.wparents, self.wbones)
        self.mag_ref = self.wcs["Magazine"]
        self.mag_axis = self.mag_ref.vec((0, 0, 1))              # up the grip, gun space
        self.mag_base = src["magazine_bounds"]["min"][2]          # bottom of the magazine along its axis

        # hand reference points, in the space of the left hand bone: palm centre on the palm surface
        hl = self.base_cs["hand_l"]
        knuckle = hl.ipt(self.base_cs["middle_01_l"].t)
        self.palm = vadd(vmul(knuckle, 0.5), (0.0, 0.0, 2.0))
        self.grip_on_gun = self.base_cs["hand_l"].rel(self.gun0)

        # magazine held in the left hand: its base on the palm, its axis along the palm normal
        self.mag_in_hand = Xf(qfrom_axes((1, 0, 0), (0, 0, 1)), vadd(self.palm, (0.0, 0.0, -self.mag_base)))

        # finger poses
        self.fingers_l = [b for b in self.bones if b.endswith("_l") and b.split("_")[0] in ("index", "middle", "ring", "pinky", "thumb")]
        self.thumb_r = ["thumb_01_r", "thumb_02_r", "thumb_03_r"]
        mocap = src["mocap_fingers"]
        self.poses = {"grip": {b: self.base_local[b].q for b in self.fingers_l}}
        for name, frame in FINGER_POSES.items():
            self.poses[name] = {b: tuple(mocap[b][frame]) for b in self.fingers_l}
        # right thumb pressing: the motion capture thumb at its most bent during the release, applied to the hold
        press_frame = max(range(3, 12), key=lambda f: qangle(mocap["thumb_02_r"][0], mocap["thumb_02_r"][f]))
        self.thumb_press = {}
        for b in self.thumb_r:
            delta = qmul(qinv(tuple(mocap[b][0])), tuple(mocap[b][press_frame]))
            self.thumb_press[b] = qnorm(qmul(self.base_local[b].q, delta))

        # arm lengths
        self.reach = {}
        for side in "lr":
            u = self.base_cs["upperarm_" + side].t
            e = self.base_cs["lowerarm_" + side].t
            h = self.base_cs["hand_" + side].t
            self.reach[side] = (vlen(vsub(e, u)), vlen(vsub(h, e)))

    def fk(self, local, parents=None, bones=None):
        parents = parents or self.parents
        bones = bones or self.bones
        cs = {}

        def get(b):
            if b not in cs:
                p = parents.get(b)
                cs[b] = local[b] * get(p) if p else local[b]
            return cs[b]

        for b in bones:
            get(b)
        return cs

    # -- spaces
    def view_to_cs(self, x):
        return x * self.cam

    def cs_to_view(self, x):
        return x * self.cam.inv()

    def gun_at(self, t):
        """Right hand (component space) at time t"""
        p = hermite([k[0] for k in GUN_KEYS], t, lambda i: GUN_KEYS[i][1] + GUN_KEYS[i][2])
        d, (cant, pitch, yaw) = p[:3], p[3:]
        q = qmul(qaxis((0, 0, 1), -yaw), qmul(qaxis((0, 1, 0), -pitch), qaxis((1, 0, 0), -cant)))
        hand_view = self.cs_to_view(self.base_cs["hand_r"])
        moved = hand_view * translate(vmul(self.pivot, -1)) * rotate(q) * translate(vadd(self.pivot, d))
        return self.view_to_cs(moved)

    def mag_gun(self, s):
        """Magazine in gun space, s cm below its seat along the grip"""
        return Xf(self.mag_ref.q, vsub(self.mag_ref.t, vmul(self.mag_axis, s)))

    def mag_s(self, t):
        if t <= MAG_ALIGN:
            return MAG_ALIGN_DISTANCE
        if t >= MAG_SEAT:
            return 0.0
        u = (t - MAG_ALIGN) / (MAG_SEAT - MAG_ALIGN)
        return MAG_ALIGN_DISTANCE * (1 - (1 - (1 - u) ** 2) ** 1)  # quick in, slows as it seats

    def left_key(self, key, gun):
        """Left hand of a key in component space, with the gun of the current frame"""
        space = key["space"]
        if space == "grip":
            return (self.grip_on_gun * translate(key["offset"])) * gun
        if space == "mag":
            return self.mag_in_hand.inv() * self.mag_gun(self.mag_s(key["t"])) * gun
        if space == "gun":
            return Xf((0, 0, 0, 1), key["pos"]) * gun
        if space == "view":
            q = (0, 0, 0, 1)
            if key["rot"] == "belt":
                q = qfrom_axes(*BELT_HAND)
            return self.view_to_cs(Xf(q, key["pos"]))
        raise ValueError(space)

    def left_rot_defined(self, key):
        if key["space"] in ("grip", "mag"):
            return True
        return key.get("rot") not in (None,)

    def left_at(self, t, gun):
        # in contact with the magazine: the hand follows it
        if MAG_ALIGN <= t <= MAG_PUSH_END:
            return self.mag_in_hand.inv() * self.mag_gun(self.mag_s(t)) * gun

        times = [k["t"] for k in LEFT_KEYS]
        evaluated = [self.left_key(k, gun) for k in LEFT_KEYS]
        pos = hermite(times, t, lambda i: evaluated[i].t)

        # rotation: between the keys that define one
        rot_keys = [i for i, k in enumerate(LEFT_KEYS) if self.left_rot_defined(k)]
        rtimes = [times[i] for i in rot_keys]
        j, u = segment(rtimes, t)
        q = qslerp(evaluated[rot_keys[j]].q, evaluated[rot_keys[j + 1]].q, u)
        return Xf(q, pos)

    def left_elbow_dir(self, t, shoulder, hand):
        base_dir = self.cam.ivec(vnorm(vsub(self.base_cs["lowerarm_l"].t, vmul(vadd(self.base_cs["upperarm_l"].t, self.base_cs["hand_l"].t), 0.5))))
        times = [k[0] for k in LEFT_ELBOW]
        i, u = segment(times, t)
        a = LEFT_ELBOW[i][1] or base_dir
        b = LEFT_ELBOW[i + 1][1] or base_dir
        return self.cam.vec(vnorm(vlerp(vnorm(a), vnorm(b), u)))

    def mag_at(self, t, gun, left):
        """Magazine bone, component space, and its scale (0 = hidden)"""
        if t < MAG_OUT_START:
            return self.mag_gun(0.0) * gun, 1.0
        if t <= MAG_OUT_END:
            u = (t - MAG_OUT_START) / (MAG_OUT_END - MAG_OUT_START)
            return self.mag_gun(MAG_OUT_DISTANCE * u * u) * gun, 1.0
        if t < MAG_HIDE:
            # free fall from where it left the grip, with the speed it had, slowly tumbling
            start_gun = self.gun_at(MAG_OUT_END)
            start = self.mag_gun(MAG_OUT_DISTANCE) * start_gun
            speed = vmul(start_gun.vec(vmul(self.mag_axis, -1)), 2 * MAG_OUT_DISTANCE / (MAG_OUT_END - MAG_OUT_START))
            dt = t - MAG_OUT_END
            down = self.cam.vec((0, 0, -1))
            p = vadd(start.t, vadd(vmul(speed, dt), vmul(down, 0.5 * 980 * dt * dt)))
            q = qmul(qaxis(self.cam.vec((0, 1, 0)), -120 * dt), start.q)
            return Xf(q, p), 1.0
        if t < MAG_GRAB:
            return self.mag_gun(0.0) * gun, 0.0
        if t < MAG_ALIGN:
            return self.mag_in_hand * left, 1.0
        return self.mag_gun(self.mag_s(t)) * gun, 1.0

    def solve_arm(self, cs, side, target, pole_dir):
        """Two bone IK: rotates the upper arm and the forearm so the hand reaches the target, elbow toward pole_dir"""
        up, lo, ha = "upperarm_" + side, "lowerarm_" + side, "hand_" + side
        s, e, h = cs[up].t, cs[lo].t, cs[ha].t
        l1, l2 = vlen(vsub(e, s)), vlen(vsub(h, e))
        d = vsub(target.t, s)
        dist = vlen(d)
        unreachable = max(0.0, dist - (l1 + l2) * 0.999)
        dist = max(min(dist, (l1 + l2) * 0.999), abs(l1 - l2) + 0.01)
        n = vnorm(d)
        pole = vsub(pole_dir, vmul(n, vdot(pole_dir, n)))
        pole = vnorm(pole)
        a = max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)))
        new_e = vadd(s, vadd(vmul(n, a * l1), vmul(pole, math.sqrt(max(0.0, 1 - a * a)) * l1)))
        new_h = vadd(s, vmul(n, dist))

        qu = qnorm(qmul(qbetween(vsub(e, s), vsub(new_e, s)), cs[up].q))
        upper = Xf(qu, s)
        lower = cs[lo].rel(cs[up]) * upper
        hand_now = lower.pt(cs[ha].rel(cs[lo]).t)
        lower = Xf(qnorm(qmul(qbetween(vsub(hand_now, lower.t), vsub(new_h, lower.t)), lower.q)), lower.t)
        cs[up], cs[lo], cs[ha] = upper, lower, Xf(target.q, new_h)
        return unreachable

    def twist(self, cs, local, side):
        """Spreads the twist of the hand around the forearm over the twist bones"""
        lo, ha = "lowerarm_" + side, "hand_" + side
        rel_now = qmul(qinv(cs[lo].q), cs[ha].q)
        rel_base = qmul(qinv(self.base_cs[lo].q), self.base_cs[ha].q)
        delta = qmul(rel_now, qinv(rel_base))
        tw = qnorm((delta[0], 0.0, 0.0, delta[3]))
        angle = math.degrees(2 * math.atan2(tw[0], tw[3]))
        if angle > 180:
            angle -= 360
        for bone, share in (("lowerarm_twist_01_" + side, 0.66), ("lowerarm_twist_02_" + side, 0.33)):
            if bone in local:
                local[bone] = Xf(qnorm(qmul(qaxis((1, 0, 0), angle * share), self.base_local[bone].q)), self.base_local[bone].t)
        return angle

    def frame(self, t):
        gun_hand = self.gun_at(t)
        gun = self.socket * gun_hand
        left = self.left_at(t, gun)

        cs = dict(self.base_cs)
        # right arm: elbow keeps its side
        r_mid = vmul(vadd(cs["upperarm_r"].t, cs["hand_r"].t), 0.5)
        unreach_r = self.solve_arm(cs, "r", gun_hand, vsub(cs["lowerarm_r"].t, r_mid))
        unreach_l = self.solve_arm(cs, "l", left, self.left_elbow_dir(t, cs["upperarm_l"].t, left.t))

        local = dict(self.base_local)
        for b in ("upperarm_r", "lowerarm_r", "hand_r", "upperarm_l", "lowerarm_l", "hand_l"):
            local[b] = cs[b].rel(cs[self.parents[b]])
        twist_r = self.twist(cs, local, "r")
        twist_l = self.twist(cs, local, "l")

        # fingers
        times = [k[0] for k in LEFT_FINGERS]
        i, u = segment(times, t)
        weights = {}
        for name in self.poses:
            weights[name] = LEFT_FINGERS[i][1].get(name, 0.0) * (1 - u) + LEFT_FINGERS[i + 1][1].get(name, 0.0) * u
        for b in self.fingers_l:
            q = None
            total = 0.0
            for name, w in weights.items():
                if w <= 1e-6:
                    continue
                total += w
                q = self.poses[name][b] if q is None else qslerp(q, self.poses[name][b], w / total)
            local[b] = Xf(q, self.base_local[b].t)
        press = linear_track(THUMB_PRESS, t)
        for b in self.thumb_r:
            local[b] = Xf(qslerp(self.base_local[b].q, self.thumb_press[b], press), self.base_local[b].t)

        full = self.fk(local)
        mag, mag_scale = self.mag_at(t, gun, full["hand_l"])
        return dict(local=local, cs=full, gun=gun, mag=mag, mag_scale=mag_scale,
                    unreach=(unreach_r, unreach_l), twist=(twist_r, twist_l), left_target=left)

    def weapon_local(self, f):
        """Weapon bone local transforms of a frame"""
        local = dict(self.wlocal)
        mag_gun = f["mag"].rel(f["gun"])
        in_grip = mag_gun.rel(self.wcs["Grip"])
        local["Magazine"] = Xf(in_grip.q, in_grip.t, (f["mag_scale"],) * 3)
        return local


def bake(src):
    rig = Rig(src)
    frames = [rig.frame(k / float(FPS)) for k in range(NUM_KEYS)]
    return rig, frames


# ---------------------------------------------------------------------------------------------------------------------
# Checks: what the camera sees
# ---------------------------------------------------------------------------------------------------------------------

FP_FOV = 70.0
ASPECT = 16.0 / 9.0
TAN = math.tan(math.radians(FP_FOV * 0.5))


def project(p):
    """View space point -> screen (0..1, 0..1), None behind the camera"""
    if p[0] <= 1.0:
        return None
    return (0.5 + 0.5 * (p[1] / p[0]) / TAN, 0.5 - 0.5 * (p[2] / p[0]) / (TAN / ASPECT))


def segment_distance(p, a, b):
    ab = vsub(b, a)
    u = max(0.0, min(1.0, vdot(vsub(p, a), ab) / (vdot(ab, ab) or 1.0)))
    return vlen(vsub(p, vadd(a, vmul(ab, u))))


def checks(rig, f):
    v = lambda b: rig.cam.ipt(f["cs"][b].t)
    out = {}
    for side in "lr":
        s, e, h = v("upperarm_" + side), v("lowerarm_" + side), v("hand_" + side)
        out["eye_" + side] = min(segment_distance((0, 0, 0), s, e), segment_distance((0, 0, 0), e, h))
        # arm and shoulder in the centre of the screen: the shoulder, the upper arm and the forearm up to the wrist area
        central = 0.0
        for k in range(21):
            u = k / 20.0
            p = vlerp(s, e, u * 2) if u <= 0.5 else vlerp(e, h, (u - 0.5) * 2 * 0.75)
            sp = project(p)
            if sp and abs(sp[0] - 0.5) < 0.2 and abs(sp[1] - 0.5) < 0.2:
                central += 1
        out["central_" + side] = central
    out["unreach"] = f["unreach"]
    # magazine in sight: screen distance (pixels, 1920 wide) from the base of the magazine well to the right wrist and
    # palm, minus their apparent size. Negative: hidden behind the hand
    base = rig.cam.ipt(f["gun"].pt(vsub(rig.mag_ref.t, vmul(rig.mag_axis, -rig.mag_base))))
    sb = project(base)
    clear = -99.0
    if sb:
        px = 1920.0
        clear = 99.0
        for a, b, r in (("lowerarm_twist_01_r", "hand_r", 4.5), ("hand_r", "middle_01_r", 4.5)):
            pa, pb = v(a), v(b)
            sa, sbb = project(pa), project(pb)
            if not sa or not sbb:
                continue
            ab = (sbb[0] - sa[0], (sbb[1] - sa[1]) / ASPECT)
            ap = (sb[0] - sa[0], (sb[1] - sa[1]) / ASPECT)
            u = max(0.0, min(1.0, (ab[0] * ap[0] + ab[1] * ap[1]) / ((ab[0] ** 2 + ab[1] ** 2) or 1)))
            dx, dy = ap[0] - ab[0] * u, ap[1] - ab[1] * u
            depth = pa[0] + (pb[0] - pa[0]) * u
            radius = r / depth / TAN * 0.5
            clear = min(clear, (math.hypot(dx, dy) - radius) * px)
    out["mag_clear"] = clear
    hand = f["cs"]["hand_l"]
    out["hand_err"] = vlen(vsub(hand.t, f["left_target"].t))
    return out


def preview(rig, frames, path):
    from PIL import Image, ImageDraw

    W, H = 384, 216
    cols = 6
    step = 2
    shown = list(range(0, NUM_KEYS, step))
    rows = (len(shown) + cols - 1) // cols
    sheet = Image.new("RGB", (W * cols, H * rows), (40, 40, 44))
    focal = (W * 0.5) / TAN

    def sc(p):
        q = project(p)
        return None if q is None else (q[0] * W, q[1] * H)

    def box(draw, xf, mn, mx, fill, outline):
        c = [xf.pt((x, y, z)) for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])]
        pts = [sc(rig.cam.ipt(p)) for p in c]
        if any(p is None for p in pts):
            return
        # convex hull of the projected corners
        pts = sorted(set(pts))
        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        lower, upper = [], []
        for p in pts:
            while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
                lower.pop()
            lower.append(p)
        for p in reversed(pts):
            while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
                upper.pop()
            upper.append(p)
        draw.polygon(lower[:-1] + upper[:-1], fill=fill, outline=outline)

    for n, k in enumerate(shown):
        f = frames[k]
        img = Image.new("RGB", (W, H), (92, 96, 104))
        d = ImageDraw.Draw(img)
        d.rectangle([W * 0.3, H * 0.3, W * 0.7, H * 0.7], outline=(130, 70, 70))
        v = lambda b: rig.cam.ipt(f["cs"][b].t)
        gun = f["gun"]
        # pistol: frame and grip, slide, magazine
        box(d, gun, (-1.6, -4.5, -6.0), (1.6, 3.0, 6.3), (50, 50, 55), (20, 20, 20))
        box(d, gun, (-2.6, -5.07, 6.3), (2.6, 16.8, 12.4), (210, 210, 205), (60, 60, 60))
        if f["mag_scale"] > 0:
            mb = rig.src["magazine_bounds"]
            box(d, f["mag"], mb["min"], mb["max"], (200, 150, 40), (90, 60, 10))
        # arms: thickness from the distance
        for side, col in (("l", (235, 180, 150)), ("r", (225, 200, 170))):
            chain = [("clavicle_" + side, "upperarm_" + side, 5.5), ("upperarm_" + side, "lowerarm_" + side, 5.0), ("lowerarm_" + side, "hand_" + side, 4.0)]
            for a, b, r in chain:
                pa, pb = v(a), v(b)
                sa, sb = sc(pa), sc(pb)
                if sa and sb:
                    width = max(1, int(r * focal / max(5.0, (pa[0] + pb[0]) * 0.5)))
                    d.line([sa, sb], fill=col, width=width)
            for finger in ("index", "middle", "ring", "pinky", "thumb"):
                pts = [sc(v("hand_" + side))] + [sc(v("%s_0%d_%s" % (finger, j, side))) for j in (1, 2, 3)]
                if all(pts):
                    d.line(pts, fill=(250, 220, 200) if side == "l" else (240, 230, 210), width=2)
        c = checks(rig, f)
        d.text((4, 2), "t=%.2f  eyeL %.0f eyeR %.0f  ctrL %d  reach %.1f/%.1f err %.1f" % (k / float(FPS), c["eye_l"], c["eye_r"], c["central_l"], c["unreach"][0], c["unreach"][1], c["hand_err"]), fill=(255, 255, 255))
        sheet.paste(img, ((n % cols) * W, (n // cols) * H))
    sheet.save(path)


def report(rig, frames):
    worst = dict(eye_l=99, eye_r=99, central_l=0, central_r=0, unreach=0, hand_err=0, mag_clear_drop=99, mag_clear_insert=99)
    for k, f in enumerate(frames):
        c = checks(rig, f)
        worst["eye_l"] = min(worst["eye_l"], c["eye_l"])
        worst["eye_r"] = min(worst["eye_r"], c["eye_r"])
        worst["central_l"] = max(worst["central_l"], c["central_l"])
        worst["central_r"] = max(worst["central_r"], c["central_r"])
        worst["unreach"] = max(worst["unreach"], max(c["unreach"]))
        worst["hand_err"] = max(worst["hand_err"], c["hand_err"])
        t = k / float(FPS)
        if MAG_OUT_START <= t <= MAG_OUT_END:
            worst["mag_clear_drop"] = min(worst["mag_clear_drop"], c["mag_clear"])
        if MAG_ALIGN <= t <= MAG_SEAT:
            worst["mag_clear_insert"] = min(worst["mag_clear_insert"], c["mag_clear"])
    return worst


# ---------------------------------------------------------------------------------------------------------------------
# Unreal assets
# ---------------------------------------------------------------------------------------------------------------------


def log(text):
    if unreal:
        unreal.log_warning("[create_fp_pistol_reload] " + text)
    else:
        print(text)


def to_unreal_q(x):
    t = unreal.Transform()
    t.translation = unreal.Vector(*x.t)
    t.rotation = unreal.Quat(*x.q)
    t.scale3d = unreal.Vector(*x.s)
    return t


def sequence(name, skeleton_path, preview_mesh_path):
    path = OUT + "/" + name
    assets = unreal.EditorAssetLibrary
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    factory = unreal.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton", unreal.load_asset(skeleton_path))
    factory.set_editor_property("preview_skeletal_mesh", unreal.load_asset(preview_mesh_path))
    created = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, OUT, unreal.AnimSequence, factory)
    if not created:
        raise RuntimeError("could not create " + path)
    return created


def write(seq, bone_names, frames_local):
    flat = []
    for b in bone_names:
        for f in frames_local:
            flat.append(to_unreal_q(f[b]))
    if not unreal.ShooterAnimationEditorLibrary.write_animation_keys(seq, FPS, NUM_KEYS, [unreal.Name(b) for b in bone_names], flat):
        raise RuntimeError("could not write the keys of " + seq.get_name())


def main_unreal():
    src = json.load(open(SOURCE))
    rig, frames = bake(src)
    log("checks: %s" % report(rig, frames))

    arms = sequence(ARMS_ASSET, SKELETON, ARMS_PREVIEW_MESH)
    write(arms, rig.bones, [f["local"] for f in frames])
    arms.set_editor_property("enable_root_motion", False)
    weapon = sequence(WEAPON_ASSET, WEAPON_SKELETON, WEAPON_PREVIEW_MESH)
    write(weapon, rig.wbones, [rig.weapon_local(f) for f in frames])
    unreal.EditorAssetLibrary.save_loaded_asset(arms)
    unreal.EditorAssetLibrary.save_loaded_asset(weapon)
    log("wrote %s (%d bones) and %s (%d bones), %d keys" % (ARMS_ASSET, len(rig.bones), WEAPON_ASSET, len(rig.wbones), NUM_KEYS))

    # anim set: the reload and the view it was made for
    anim_set = unreal.load_asset(ANIM_SET)
    anim_set.set_editor_property("reload", arms)
    anim_set.set_editor_property("reload_view", to_unreal_q(rig.cam))
    unreal.EditorAssetLibrary.save_loaded_asset(anim_set)

    # pistol: the weapon animation, no more third person reload, the sounds at the moments of the animation
    bp_class = unreal.load_object(None, PISTOL_BP + ".BP_ShooterWeapon_Pistol_C")
    cdo = unreal.get_default_object(bp_class)
    cdo.set_editor_property("reload_weapon_animation", weapon)
    cdo.set_editor_property("reload_animation", None)
    reload_time = cdo.get_editor_property("reload_time")
    sounds = list(cdo.get_editor_property("reload_sounds"))
    # magazine out, magazine in, then the third sound (bolt release) on the palm slap that seats it
    moments = [MAG_OUT_START + 0.01, MAG_SEAT - 0.02, MAG_PUSH_END - 0.03]
    for sound, moment in zip(sounds, moments):
        sound.set_editor_property("time_ratio", round(moment / reload_time, 3))
    cdo.set_editor_property("reload_sounds", sounds)
    unreal.EditorAssetLibrary.save_asset(PISTOL_BP)
    log("pistol: reload sounds at %s s" % [round(m, 2) for m in moments])


if __name__ == "__main__":
    if unreal:
        main_unreal()
    else:
        source = json.load(open(SOURCE))
        rig, frames = bake(source)
        print(report(rig, frames))
        if "--preview" in sys.argv:
            preview(rig, frames, sys.argv[sys.argv.index("--preview") + 1])
