# Strike Force - Lot 21: photographic sky. Run in the full editor with the HDRI Backdrop plugin of the engine enabled for
# this run only (Tools/Automation/run_editor.ps1 -Plugins HDRIBackdrop): the panorama is copied into the project, which
# does not need the plugin afterwards.
#
#   T_SF_Sky_Veiled   copy of the panorama "ostrich_road_4k" shipped with the engine: a low sun behind a veil of high cloud
#   M_SF_SkyDome      unlit sky material for a dome around the map: the panorama turned to the sun of the map, a band of
#                     haze over the horizon (it hides the ground of the photograph), a glow around the sun
#   MI_SF_Sky_Veiled  instance used by the map builders, which set its parameters from their look settings
#
# Environment: SF_REPORT (report file)
import os
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["SF_IMPORT_LIBRARY"] = "1"
from setup_weapon_feel_assets import Graph, lc, load_or_create

REPORT = os.environ.get("SF_REPORT", os.path.join(unreal.Paths.project_saved_dir(), "Lot21", "sky_setup.txt"))
SOURCE = "/HDRIBackdrop/Textures/ostrich_road_4k"
SKY_DIR = "/Game/Environment/Sky"
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
lines = []


def log(text):
    lines.append(str(text))
    unreal.log("[Lot21Sky] " + str(text))


def sat(g, a):
    return g.single(unreal.MaterialExpressionSaturate, a)


def lerp(g, a, b, alpha):
    node = g.node(unreal.MaterialExpressionLinearInterpolate)
    g.link(a, node, "A")
    g.link(b, node, "B")
    g.link(alpha, node, "Alpha")
    return node


def pair(g, a, b):
    node = g.node(unreal.MaterialExpressionAppendVector)
    g.link(a, node, "A")
    g.link(b, node, "B")
    return node


def power(g, base, exponent):
    node = g.node(unreal.MaterialExpressionPower)
    g.link(base, node, "Base")
    g.link(exponent, node, "Exp")
    return node


def build():
    path = SKY_DIR + "/T_SF_Sky_Veiled"
    if not eal.does_asset_exist(path):
        if not eal.does_asset_exist(SOURCE):
            log("ERROR the panorama %s is not available: run with -Plugins HDRIBackdrop" % SOURCE)
            return
        eal.duplicate_asset(SOURCE, path)
        log("panorama copied to %s" % path)
    cube = eal.load_asset(path)
    eal.save_loaded_asset(cube, False)

    mat, created = load_or_create(SKY_DIR, "M_SF_SkyDome", unreal.Material, unreal.MaterialFactoryNew())
    if not created:
        # one call leaves part of a large graph behind: repeated until the graph is empty
        for _ in range(12):
            if mel.get_num_material_expressions(mat) == 0:
                break
            mel.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("is_sky", True)
    g = Graph(mat)
    # direction of the view, from the eye to the dome
    view = g.mul_c(g.node(unreal.MaterialExpressionCameraVectorWS), -1.0)
    x, y, z = g.mask(view, "r"), g.mask(view, "g"), g.mask(view, "b")
    # the panorama is turned around the vertical axis: cosine and sine of the angle, set by the map builder
    cos_yaw, sin_yaw = g.scalar("SkyYawCos", 1.0), g.scalar("SkyYawSin", 0.0)
    turned = pair(g, pair(g, g.sub(g.mul(x, cos_yaw), g.mul(y, sin_yaw)), g.add(g.mul(x, sin_yaw), g.mul(y, cos_yaw))), z)
    sample = g.node(unreal.MaterialExpressionTextureSampleParameterCube, parameter_name="Sky", texture=cube)
    g.link(turned, sample, "UVs")
    gray = g.node(unreal.MaterialExpressionDesaturation)
    g.link(sample, gray, "")
    g.link(g.scalar("SkyDesaturation", 0.25), gray, "Fraction")
    sky = g.mul(g.mul(gray, g.vector("SkyTint", lc(1.0, 1.0, 1.0))), g.scalar("SkyIntensity", 1.0))
    # haze: full at the horizon and below it, gone at HazeHeight (sine of the elevation)
    up = g.single(unreal.MaterialExpressionSaturate, z)
    band = power(g, sat(g, g.sub(g.const(1.0), g.op(unreal.MaterialExpressionDivide, up, g.scalar("HazeHeight", 0.22)))), g.scalar("HazeExponent", 2.2))
    below = sat(g, g.mul_c(z, -40.0))
    haze_amount = g.op(unreal.MaterialExpressionMax, g.mul(band, g.scalar("HazeAmount", 0.9)), below)
    haze = g.mul(g.vector("HazeColor", lc(0.80, 0.74, 0.66)), g.scalar("HazeIntensity", 1.0))
    color = lerp(g, sky, haze, haze_amount)
    # glow around the sun of the map
    toward = g.node(unreal.MaterialExpressionDotProduct)
    g.link(view, toward, "A")
    g.link(g.vector("SunDirection", lc(0.0, 0.0, 1.0)), toward, "B")
    glow = g.mul(g.mul(power(g, sat(g, toward), g.scalar("GlowExponent", 24.0)), g.vector("GlowColor", lc(1.0, 0.86, 0.68))), g.scalar("GlowIntensity", 1.5))
    g.output(g.add(color, glow), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    log("material M_SF_SkyDome built")

    mi, _ = load_or_create(SKY_DIR, "MI_SF_Sky_Veiled", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, mat)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
    log("instance MI_SF_Sky_Veiled ready")
    for check in ("T_SF_Sky_Veiled", "M_SF_SkyDome", "MI_SF_Sky_Veiled"):
        log("CHECK %s exists=%s" % (check, eal.does_asset_exist(SKY_DIR + "/" + check)))


def main():
    try:
        build()
    except Exception:
        log("EXCEPTION\n" + traceback.format_exc())
    finally:
        os.makedirs(os.path.dirname(REPORT), exist_ok=True)
        with open(REPORT, "w", encoding="utf-8") as report:
            report.write("\n".join(lines))


runner = {"tick": 0, "handle": None}


def on_tick(delta_time):
    runner["tick"] += 1
    if runner["tick"] != 40:
        return
    unreal.unregister_slate_post_tick_callback(runner["handle"])
    main()
    if os.environ.get("SF_QUIT_EDITOR", "0") == "1":
        unreal.SystemLibrary.quit_editor()


runner["handle"] = unreal.register_slate_post_tick_callback(on_tick)
