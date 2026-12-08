"""
Lot 11: read only check of the SMG and SR96 assets. Writes Saved/Lot11/assets_check.json:
- every asset under /Game/Weapons/SMG, /Game/Weapons/SR96, /Game/Weapons/Shared/Retarget and the new Blueprints, with its
  package dependencies that don't exist (broken references), and any reference to /Game/MP7;
- the values of the two weapon Blueprints, read back from the saved assets.

    UnrealEditor-Cmd.exe StrikeForce.uproject -run=pythonscript -script="<absolute path>/Tools/AssetSetup/check_lot11_assets.py"
        -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended -nullrhi
"""
import unreal, json, os

EAL = unreal.EditorAssetLibrary
registry = unreal.AssetRegistryHelpers.get_asset_registry()
out = {"broken": [], "mp7": [], "counts": {}, "weapons": {}}

roots = ["/Game/Weapons/SMG", "/Game/Weapons/SR96", "/Game/Weapons/Shared/Retarget"]
extra = ["/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_SMG", "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_SR96",
         "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/BP_ShooterProjectile_SniperBullet"]
packages = []
for root in roots:
    found = [p.split(".")[0] for p in EAL.list_assets(root, recursive=True, include_folder=False)]
    out["counts"][root] = len(found)
    packages += found
packages += extra

options = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
for package in packages:
    for dependency in registry.get_dependencies(package, options) or []:
        dependency = str(dependency)
        if dependency.startswith("/Game/MP7"):
            out["mp7"].append([package, dependency])
        if dependency.startswith("/Game/") and not EAL.does_asset_exist(dependency) and not registry.get_assets_by_package_name(dependency):
            out["broken"].append([package, dependency])
out["checked_packages"] = len(packages)

PROPS = ["weapon_name", "damage", "max_range", "projectile_class", "magazine_size", "reserve_magazines", "reload_time", "full_auto", "refire_rate", "equip_time",
         "holster_time", "manual_cycle", "cycle_delay", "cycle_time", "aim_field_of_view", "aim_zoom_fields_of_view", "scope_overlay", "first_person_field_of_view",
         "first_person_attach_socket", "first_person_anim_set", "muzzle_socket_name", "fire_sound", "fire_sound_first_person", "reload_sounds", "cycle_sounds",
         "reload_weapon_animation", "fire_weapon_animation", "cycle_weapon_animation", "attached_parts", "shell_casing_class"]
for name in ["BP_ShooterWeapon_SMG", "BP_ShooterWeapon_SR96"]:
    path = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/" + name
    cdo = unreal.get_default_object(unreal.load_object(None, "%s.%s_C" % (path, name)))
    values = {}
    for p in PROPS:
        try:
            v = cdo.get_editor_property(p)
            values[p] = str(v)[:200] if not isinstance(v, unreal.Array) else "%d entries" % len(v)
        except Exception as e:
            values[p] = "ERR " + str(e)[:80]
    for c in ("first_person_mesh", "third_person_mesh"):
        values[c] = str(cdo.get_editor_property(c).get_editor_property("skeletal_mesh_asset"))[:160]
    out["weapons"][name] = values

# textures of the packs: size and group (memory budget of the RTX 4060 8 GB target)
textures = []
for root in ["/Game/Weapons/SMG/Pack", "/Game/Weapons/SR96/Pack"]:
    for path in EAL.list_assets(root, recursive=True, include_folder=False):
        asset = unreal.load_asset(path)
        if isinstance(asset, unreal.Texture2D):
            textures.append([path.split(".")[0].split("/")[-1], asset.blueprint_get_size_x(), asset.blueprint_get_size_y(), str(asset.get_editor_property("lod_group")).split(".")[-1].split(":")[0],
                             str(asset.get_editor_property("compression_settings")).split(".")[-1].split(":")[0]])
out["textures"] = textures

character = unreal.get_default_object(unreal.load_object(None, "/Game/Variant_Shooter/Blueprints/BP_ShooterCharacter.BP_ShooterCharacter_C"))
out["loadout"] = [str(s) for s in character.get_editor_property("default_loadout")]
sniper = unreal.get_default_object(unreal.load_object(None, "/Game/Variant_Shooter/Blueprints/Pickups/Projectiles/BP_ShooterProjectile_SniperBullet.BP_ShooterProjectile_SniperBullet_C"))
movement = sniper.get_editor_property("projectile_movement")
out["sniper_bullet_speed"] = [movement.get_editor_property("initial_speed"), movement.get_editor_property("max_speed")]

folder = unreal.Paths.project_saved_dir() + "Lot11"
os.makedirs(folder, exist_ok=True)
json.dump(out, open(folder + "/assets_check.json", "w"), indent=1)
unreal.log_warning("[check_lot11_assets] %d packages, %d broken references, %d to /Game/MP7" % (len(packages), len(out["broken"]), len(out["mp7"])))
