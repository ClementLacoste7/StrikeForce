# Strike Force - Lot 22: side and top pictures of each weapon, taken in the full editor without perspective, to measure
# where the attachments go and to judge the models (Tools/Automation/run_editor.ps1).
#
# For each weapon Blueprint (and each extra mesh of SF_MEASURE_EXTRA) the actor is put at the origin of the open level
# (nothing is saved) and captured by an orthographic camera: from its right side and from above, once with its own
# materials (base color) and once as a plain silhouette. A JSON file gives, for each picture, the place of the camera and
# the size of a pixel, the sight line of the weapon and its muzzle: Tools/AssetSetup/weapon_mounts.py reads the
# silhouettes to find the top and the underside of the weapon along its barrel.
#
# Output folder: SF_MEASURE_OUT (default Saved/Lot22/weapons). Environment: SF_REPORT, SF_MEASURE_ONLY (names),
# SF_MEASURE_EXTRA (asset paths separated by commas, static or skeletal meshes)
import json
import os
import traceback

import unreal

OUT = os.environ.get("SF_MEASURE_OUT", os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Lot22", "weapons"))
REPORT = os.environ.get("SF_REPORT", os.path.join(OUT, "measure.txt"))
ONLY = [n for n in os.environ.get("SF_MEASURE_ONLY", "").split(",") if n]
EXTRA = [n for n in os.environ.get("SF_MEASURE_EXTRA", "").split(",") if n]
WEAPONS = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
NAMES = ["Rifle", "AK47", "AKS", "Pistol", "SMG", "SR96"]
WIDTH_CM = 170.0
SIZE = (1920, 960)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
eal = unreal.EditorAssetLibrary
lines = []
spawned = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot22Measure] " + str(text))


def world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def vec(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def capture(actors, center, direction, up, name, source):
    """Orthographic picture looking along direction, the up of the picture along up. Returns the file name"""
    rt = unreal.RenderingLibrary.create_render_target2d(world(), SIZE[0], SIZE[1], unreal.TextureRenderTargetFormat.RTF_RGBA8)
    location = center - direction * 500.0
    rotation = unreal.MathLibrary.make_rot_from_xz(direction, up)
    cam = eas.spawn_actor_from_class(unreal.SceneCapture2D, location, rotation)
    spawned.append(cam)
    cc = cam.capture_component2d
    cc.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
    cc.set_editor_property("ortho_width", WIDTH_CM)
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", source)
    cc.set_editor_property("primitive_render_mode", unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
    for actor in actors:
        cc.show_only_actor_components(actor, True)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world(), rt, OUT, name + ".png")
    return name + ".png"


def measure(name, asset_path, is_weapon):
    asset = eal.load_asset(asset_path)
    if not asset:
        log("WARNING %s: asset not found %s" % (name, asset_path))
        return None
    actor = eas.spawn_actor_from_object(asset, unreal.Vector(0.0, 0.0, 300.0), unreal.Rotator())
    if not actor:
        log("WARNING %s: could not be placed" % name)
        return None
    spawned.append(actor)
    info = {"name": name, "asset": asset_path, "components": []}
    meshes = list(actor.get_components_by_class(unreal.MeshComponent))
    main = None
    for c in meshes:
        mesh = c.get_editor_property("skeletal_mesh_asset") if isinstance(c, unreal.SkeletalMeshComponent) else (c.static_mesh if isinstance(c, unreal.StaticMeshComponent) else None)
        info["components"].append({"component": c.get_name(), "mesh": mesh.get_path_name() if mesh else None, "kind": type(c).__name__,
                                   "materials": [m.get_name() if m else None for m in c.get_materials()]})
        if mesh and (main is None or "First" in c.get_name()):
            main = c
    if main is None:
        log("WARNING %s: no mesh component" % name)
        return info
    # in a weapon the third person copy of the mesh hides the first person one in the pictures
    for c in meshes:
        if c != main and is_weapon and isinstance(c, unreal.SkeletalMeshComponent):
            c.set_visibility(False, True)
            c.set_hidden_in_game(True, True)
    main.set_visibility(True, True)
    for prop, value in (("only_owner_see", False), ("owner_no_see", False), ("visible", True), ("hidden_in_game", False)):
        try:
            main.set_editor_property(prop, value)
        except Exception:
            pass
    to_world = main.get_world_transform()
    # the parts the weapon adds to its mesh at play (magazine, iron sights, rails): placed here the same way
    shown = [actor]
    part_components = []
    if is_weapon:
        try:
            parts = list(actor.get_editor_property("attached_parts"))
        except Exception:
            parts = []
        for part in parts:
            part_mesh = part.get_editor_property("mesh")
            if not part_mesh:
                continue
            socket = part.get_editor_property("socket")
            base_tf = to_world if str(socket) == "None" else main.get_socket_transform(socket, unreal.RelativeTransformSpace.RTS_WORLD)
            part_tf = unreal.MathLibrary.compose_transforms(part.get_editor_property("offset"), base_tf)
            part_actor = eas.spawn_actor_from_object(part_mesh, part_tf.translation, part_tf.rotation.rotator())
            if part_actor:
                part_actor.set_actor_scale3d(part_tf.scale3d)
                spawned.append(part_actor)
                shown.append(part_actor)
                part_components.append(part_actor.static_mesh_component)
                info["components"].append({"component": "part on " + str(socket), "mesh": part_mesh.get_path_name(), "kind": "AttachedPart",
                                           "materials": [m.get_name() if m else None for m in part_actor.static_mesh_component.get_materials()]})
    origin, extent = unreal.SystemLibrary.get_component_bounds(main)[0:2]
    info["main"] = main.get_name()
    info["bounds_center"] = vec(origin)
    info["bounds_extent"] = vec(extent)
    axis = None
    if is_weapon:
        try:
            feel = actor.get_editor_property("feel_settings")
            rear, front = feel.get_editor_property("sight_rear"), feel.get_editor_property("sight_front")
            info["sight_rear_mesh"], info["sight_front_mesh"] = vec(rear), vec(front)
            info["aim_eye_distance"] = feel.get_editor_property("aim_eye_distance")
            w_rear, w_front = unreal.MathLibrary.transform_location(to_world, rear), unreal.MathLibrary.transform_location(to_world, front)
            info["sight_rear_world"], info["sight_front_world"] = vec(w_rear), vec(w_front)
            axis = (w_front - w_rear)
            axis.normalize()
        except Exception as error:
            info["feel_error"] = str(error)
        try:
            socket = actor.get_editor_property("muzzle_socket_name")
            info["muzzle_socket"] = str(socket)
            info["muzzle_world"] = vec(main.get_socket_location(socket))
            muzzle_rot = main.get_socket_rotation(socket)
            info["muzzle_rotation_world"] = [muzzle_rot.pitch, muzzle_rot.yaw, muzzle_rot.roll]
            info["muzzle_socket_exists"] = bool(main.does_socket_exist(socket))
        except Exception as error:
            info["muzzle_error"] = str(error)
    if axis is None:
        # the longest side of the bounds
        axis = unreal.Vector(1.0, 0.0, 0.0) if extent.x >= extent.y and extent.x >= extent.z else (unreal.Vector(0.0, 1.0, 0.0) if extent.y >= extent.z else unreal.Vector(0.0, 0.0, 1.0))
    up = unreal.Vector(0.0, 0.0, 1.0)
    if abs(axis.z) > 0.9:
        up = unreal.Vector(1.0, 0.0, 0.0)
    side = axis.cross(up)
    side.normalize()
    up = side.cross(axis)
    up.normalize()
    info["axis_world"], info["side_world"], info["up_world"] = vec(axis), vec(side), vec(up)
    info["mesh_to_world"] = {"location": vec(to_world.translation), "rotation": [to_world.rotation.rotator().pitch, to_world.rotation.rotator().yaw, to_world.rotation.rotator().roll],
                             "scale": vec(to_world.scale3d)}
    info["cm_per_pixel"] = WIDTH_CM / SIZE[0]
    info["picture_center_world"] = vec(origin)
    base = unreal.SceneCaptureSource.SCS_BASE_COLOR
    # in both pictures the muzzle points to the right: a pixel to the right is further along the barrel. Up of the side
    # picture: the up of the weapon; up of the top picture: its side
    info["side_color"] = capture(shown, origin, side, up, name + "_side_color", base)
    info["top_color"] = capture(shown, origin, up * -1.0, side, name + "_top_color", base)
    # silhouette: the normals of the surfaces (never black where there is something, black elsewhere). A material swapped
    # here is not drawn before the end of the frame, and the dark parts of a weapon are nearly black in base color
    normals = unreal.SceneCaptureSource.SCS_NORMAL
    info["side_mask"] = capture(shown, origin, side, up, name + "_side_mask", normals)
    info["top_mask"] = capture(shown, origin, up * -1.0, side, name + "_top_mask", normals)
    log("%s: %s, bounds %s, pictures written" % (name, info["main"], info["bounds_extent"]))
    return info


def main():
    os.makedirs(OUT, exist_ok=True)
    out = []
    try:
        for name in NAMES:
            if ONLY and name not in ONLY:
                continue
            out.append(measure(name, WEAPONS + name, True))
        for path in EXTRA:
            name = path.split("/")[-1]
            if ONLY and name not in ONLY:
                continue
            out.append(measure(name, path, False))
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        for actor in spawned:
            try:
                actor.destroy_actor()
            except Exception:
                pass
        json.dump([o for o in out if o], open(os.path.join(OUT, "measure.json"), "w", encoding="utf-8"), indent=1)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 60:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
