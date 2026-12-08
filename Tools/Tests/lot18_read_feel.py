# Strike Force - Lot 18: exports the aim settings (Feel Settings) of the weapon Blueprints to a JSON file read by lot18_probe.py
# (they are editor-only for Python in -game). Commandlet: -run=pythonscript -script=<abs>/lot18_read_feel.py
import json, unreal
BP = "/Game/Variant_Shooter/Blueprints/Pickups/Weapons/BP_ShooterWeapon_"
out = {}
for w in ["Rifle", "Pistol", "SMG", "SR96", "AK47", "AKS"]:
    cdo = unreal.get_default_object(unreal.load_class(None, BP + w + ".BP_ShooterWeapon_" + w + "_C"))
    fs = cdo.get_editor_property("feel_settings")
    d = {}
    for p in ("align_sights_when_aiming", "sight_rear", "sight_front", "aim_eye_distance", "aim_transition_time", "kick_back", "kick_pitch"):
        v = fs.get_editor_property(p)
        d[p] = [round(v.x, 2), round(v.y, 2), round(v.z, 2)] if isinstance(v, unreal.Vector) else v
    for p in ("aim_field_of_view", "first_person_field_of_view", "first_person_attach_socket"):
        try:
            d[p] = str(cdo.get_editor_property(p))
        except Exception as e:
            d[p] = "ERR"
    try:
        t = cdo.get_editor_property("first_person_attach_offset")
        d["fp_offset"] = [str(t.translation), str(t.rotation.rotator())]
    except Exception:
        pass
    out[w] = d
json.dump(out, open("D:/StrikeForce_Storage/Work/Lot18/sights/feel.json", "w"), indent=1)
