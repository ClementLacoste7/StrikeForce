# Strike Force - Lot 23: pieces modelled by script for the finishing of the buildings (Blender, background).
#   SM_R4_CorrugatedSheet   a strip of corrugated sheet metal 1 m wide and 3 m high, its waves lying across it (as the
#                           ribs of the texture of the cladding), 39 waves 18 mm deep, modelled against the plane y = 0
#                           on its outer side (+y, as the facade pieces of blender_lot21_kit.py: -Y once in the engine),
#                           centered along X, its foot at z = 0. The R4 builder lays strips of it
#                           over the cladding of the garages, scaled to the height of the wall, with the world aligned
#                           material of the cladding (slot Metal_Cladding)
# Units: meters. Usage: blender -b -P blender_lot23_kit.py -- <output folder>
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import blender_lot21_kit as k21  # noqa: E402

k20 = k21.k20
kit = k20.kit
mesh_object, paint = kit.mesh_object, k20.paint


def corrugated_sheet(name, waves=39, depth=0.018, steps=8, height=3.0):
    kit.reset()
    count = waves * steps
    verts, faces = [], []
    for i in range(count + 1):
        z = height * i / count
        # the profile of the sheet: a wave of the pitch of the sheet, from the wall (y = 0) outward (+y)
        y = depth * 0.5 * (1.0 - math.cos(2.0 * math.pi * waves * i / count))
        verts.append((-0.5, y, z))
        verts.append((0.5, y, z))
    for i in range(count):
        a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2
        # facing +y (away from the wall)
        faces.append((a, d, c, b))
    ob = mesh_object(name, verts, faces)
    layer = ob.data.uv_layers.new(name="UVMap")
    for poly in ob.data.polygons:
        for loop in poly.loop_indices:
            v = ob.data.vertices[ob.data.loops[loop].vertex_index].co
            layer.data[loop].uv = (v.x + 0.5, v.z)
    paint(ob, "Metal_Cladding", normals=False)
    kit.shade(ob, 80.0)
    k20.export(name, [ob])


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        print("usage: blender -b -P blender_lot23_kit.py -- <output folder>")
        return
    kit.OUT = args[0]
    os.makedirs(kit.OUT, exist_ok=True)
    for name, build in (("SM_R4_CorrugatedSheet", corrugated_sheet),):
        build(name)
        print("built", name)


if __name__ == "__main__":
    main()
