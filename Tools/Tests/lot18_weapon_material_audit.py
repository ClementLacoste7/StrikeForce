# Strike Force - Lot 18: weapon material audit (read-only).
#
# For each weapon Blueprint: the skeletal meshes of the first and third person components (CDO), their material slots, the
# material each slot really renders (component override, else mesh default), the parent chain, the texture parameters with
# the bound textures (size, compression, sRGB, streaming, LOD group, never-stream) and the scalar/vector parameters.
# The base color textures are also exported as small PNGs, so their real colors can be looked at.
#
#   UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script=<abs path>/lot18_weapon_material_audit.py
#       -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
# Environment: SF_AUDIT_OUT (folder).

import json
import os

import unreal

OUT = os.environ.get("SF_AUDIT_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot18", "weapon_audit"))
os.makedirs(OUT, exist_ok=True)
BP = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
WEAPONS = ["Rifle", "Pistol", "SMG", "SR96", "AK47", "AKS", "GrenadeLauncher"]
mel = unreal.MaterialEditingLibrary
report = {}
exported = set()


def tex_info(tex):
    info = {"path": tex.get_path_name()}
    for prop in ("compression_settings", "srgb", "lod_group", "never_stream", "mip_gen_settings", "max_texture_size", "lod_bias", "virtual_texture_streaming"):
        try:
            info[prop] = str(tex.get_editor_property(prop))
        except Exception:
            pass
    try:
        info["size"] = [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()]
    except Exception:
        pass
    return info


def export_png(tex):
    path = tex.get_path_name()
    if path in exported:
        return
    exported.add(path)
    task = unreal.AssetExportTask()
    task.object = tex
    task.filename = os.path.join(OUT, tex.get_name() + ".png")
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.exporter = unreal.TextureExporterPNG()
    try:
        unreal.Exporter.run_asset_export_task(task)
    except Exception as error:
        unreal.log_warning("export %s: %s" % (path, error))


def material_info(mat):
    info = {"path": mat.get_path_name() if mat else None}
    if mat is None:
        return info
    chain = []
    m = mat
    while isinstance(m, unreal.MaterialInstance):
        m = m.get_editor_property("parent")
        chain.append(m.get_path_name() if m else None)
    info["parents"] = chain
    textures = {}
    try:
        for name in mel.get_texture_parameter_names(mat):
            tex = mel.get_material_instance_texture_parameter_value(mat, name) if isinstance(mat, unreal.MaterialInstance) else None
            if tex:
                textures[str(name)] = tex_info(tex)
                if any(k in str(name).lower() for k in ("base", "albedo", "color", "diffuse", "bc", "_d")):
                    export_png(tex)
            else:
                textures[str(name)] = None
    except Exception as error:
        info["tex_error"] = str(error)
    if isinstance(mat, unreal.Material) or textures == {}:
        # base material: list the textures it samples
        try:
            base = mat if isinstance(mat, unreal.Material) else mat.get_base_material()
            used = mel.get_used_textures(base)
            info["base_used_textures"] = [tex_info(t) for t in used]
            for t in used:
                if any(k in t.get_name().lower() for k in ("_bc", "_d", "albedo", "color", "basecolor", "dif")):
                    export_png(t)
        except Exception as error:
            info["used_error"] = str(error)
    info["textures"] = textures
    scalars, vectors = {}, {}
    try:
        for name in mel.get_scalar_parameter_names(mat):
            scalars[str(name)] = mel.get_material_instance_scalar_parameter_value(mat, name) if isinstance(mat, unreal.MaterialInstance) else None
        for name in mel.get_vector_parameter_names(mat):
            v = mel.get_material_instance_vector_parameter_value(mat, name) if isinstance(mat, unreal.MaterialInstance) else None
            vectors[str(name)] = [round(v.r, 3), round(v.g, 3), round(v.b, 3)] if v else None
    except Exception as error:
        info["param_error"] = str(error)
    info["scalars"] = scalars
    info["vectors"] = vectors
    return info


def mesh_info(comp):
    if comp is None:
        return None
    mesh = comp.get_editor_property("skeletal_mesh_asset") if hasattr(comp, "skeletal_mesh_asset") else None
    if mesh is None:
        try:
            mesh = comp.get_skeletal_mesh_asset()
        except Exception:
            mesh = None
    out = {"component": comp.get_name(), "mesh": mesh.get_path_name() if mesh else None, "slots": []}
    overrides = list(comp.get_editor_property("override_materials") or [])
    if mesh:
        for i, sm in enumerate(mesh.get_editor_property("materials")):
            mat = overrides[i] if i < len(overrides) and overrides[i] else sm.get_editor_property("material_interface")
            out["slots"].append({"slot": str(sm.get_editor_property("material_slot_name")), "override": bool(i < len(overrides) and overrides[i]),
                                 "material": material_info(mat)})
    return out


for w in WEAPONS:
    cls = unreal.load_class(None, BP + w + "." + "BP_ShooterWeapon_" + w + "_C")
    if cls is None:
        report[w] = "missing class"
        continue
    cdo = unreal.get_default_object(cls)
    comps = {}
    for comp in cdo.get_components_by_class(unreal.SkeletalMeshComponent):
        comps[comp.get_name()] = mesh_info(comp)
    report[w] = comps

with open(os.path.join(OUT, "weapon_materials.json"), "w") as f:
    json.dump(report, f, indent=1)
unreal.log("[WeaponAudit] done -> " + OUT)
