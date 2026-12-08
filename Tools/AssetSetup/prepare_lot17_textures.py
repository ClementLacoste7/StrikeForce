"""
Lot 17: textures of the operators and of the AKS / AK47, prepared for Unreal outside the editor (PIL).
Reads Docs/ArtDirection (never modified), writes D:/StrikeForce_Storage/Work/Lot17_Prepared/textures (SF_LOT17_PREPARED):
- at most 2048 px (budget of an RTX 4060 8 GB with ten characters on screen);
- one ORM texture per material: R ambient occlusion, G roughness, B metallic (the master material M_SF_PackedPBR);
- normals: OpenGL maps (glTF, *_OpenGL) get their green channel flipped to the DirectX convention of Unreal.
    python Tools/AssetSetup/prepare_lot17_textures.py [ArtDirection folder]
Writes textures.json: the list of textures and their role, read by setup_lot17_assets.py
"""
import json, os, sys
from PIL import Image, ImageChops, ImageOps

SRC = sys.argv[1] if len(sys.argv) > 1 else "C:/Dev/StrikeForce/Docs/ArtDirection"
# working copies on the Samsung T7 (generated, never a source): SF_LOT17_PREPARED overrides it
OUT = os.path.join(os.environ.get("SF_LOT17_PREPARED", "D:/StrikeForce_Storage/Work/Lot17_Prepared"), "textures")
os.makedirs(OUT, exist_ok=True)
MAX = 2048
done = {}


def fit(img, max_size=MAX):
    if max(img.size) > max_size:
        r = max_size / max(img.size)
        img = img.resize((max(1, round(img.size[0] * r)), max(1, round(img.size[1] * r))), Image.LANCZOS)
    return img


def gray(path, size, default):
    if path and os.path.isfile(path):
        return fit(Image.open(path).convert("L")).resize(size, Image.LANCZOS)
    return Image.new("L", size, default)


def save(img, name, role):
    img.save(os.path.join(OUT, name + ".png"), optimize=True)
    done[name] = role


def base_color(path, name, keep_alpha=False):
    img = fit(Image.open(path))
    img = img.convert("RGBA" if keep_alpha else "RGB")
    save(img, name, "bc_alpha" if keep_alpha else "bc")
    return img.size


def normal(path, name, opengl):
    img = fit(Image.open(path).convert("RGB"))
    if opengl:
        r, g, b = img.split()
        img = Image.merge("RGB", (r, ImageOps.invert(g), b))
    save(img, name, "normal")


def orm(name, size, ao=None, rough=None, metal=None, mr_gltf=None, rough_default=180, metal_default=0):
    if mr_gltf:
        mr = fit(Image.open(mr_gltf).convert("RGB")).resize(size, Image.LANCZOS)
        _, g, b = mr.split()
        img = Image.merge("RGB", (gray(ao, size, 255), g, b))
    else:
        img = Image.merge("RGB", (gray(ao, size, 255), gray(rough, size, rough_default), gray(metal, size, metal_default)))
    save(img, name, "orm")


# SWAT (Substance export, OpenGL normals)
S = os.path.join(SRC, "Skin_SWAT_Operator", "textures") + "/"
sz = base_color(S + "Body_Base_color.png", "T_SF_SWAT_Body_BC")
normal(S + "Body_Normal_OpenGL.png", "T_SF_SWAT_Body_N", True)
orm("T_SF_SWAT_Body_ORM", sz, ao=S + "Body_Mixed_AO.png", rough=S + "Body_Roughness.png")
sz = base_color(S + "HeadGear_Base_color.png", "T_SF_SWAT_HeadGear_BC")
normal(S + "HeadGear_Normal_OpenGL.png", "T_SF_SWAT_HeadGear_N", True)
orm("T_SF_SWAT_HeadGear_ORM", sz, ao=S + "HeadGear_Mixed_AO.png", rough=S + "HeadGear_Roughness.png", metal=S + "HeadGear_Metallic.png")
save(fit(Image.open(S + "HeadGear_Emissive.png").convert("RGB")), "T_SF_SWAT_HeadGear_E", "emissive")
base_color(S + "eyelashes01.png", "T_SF_SWAT_Eyelashes_BC", keep_alpha=True)

# FSB (glTF: metallicRoughness G = roughness, B = metallic; OpenGL normals)
F = os.path.join(SRC, "Skin_FSB_Operator", "textures") + "/"
for mat, short in [("boots", "Boots"), ("face", "Face"), ("gloves", "Gloves"), ("helmet", "Helmet"), ("mask", "Mask"),
                   ("night_vis_goggles", "NVG"), ("pouch.002", "Pouch"), ("uniform", "Uniform"), ("fsb_patch", "Patch")]:
    sz = base_color(F + mat + "_baseColor.jpeg", "T_SF_FSB_%s_BC" % short)
    normal(F + mat + "_normal.jpeg", "T_SF_FSB_%s_N" % short, True)
    mr = F + mat + "_metallicRoughness.jpeg"
    orm("T_SF_FSB_%s_ORM" % short, sz, mr_gltf=mr if os.path.isfile(mr) else None)
base_color(F + "eyes_baseColor.png", "T_SF_FSB_Eyes_BC")

# AKS (Substance export: the normal map is named without convention; it is DirectX, checked on the receiver)
K = os.path.join(SRC, "AKS_Weapon", "textures") + "/"
for mat, short in [("aks", "Receiver"), ("magazine", "Magazine")]:
    sz = base_color(K + mat + "_Base_color.png", "T_SF_AKS_%s_BC" % short)
    normal(K + mat + "_Normal.png", "T_SF_AKS_%s_N" % short, False)
    orm("T_SF_AKS_%s_ORM" % short, sz, ao=K + mat + "_Mixed_AO.png", rough=K + mat + "_Roughness.png", metal=K + mat + "_Metallic.png")

# AK47 (OpenGL normals)
A = os.path.join(SRC, "AK47_Weapon", "textures") + "/"
sz = base_color(A + "AK_Base_color.png", "T_SF_AK47_BC")
normal(A + "AK_Normal_OpenGL.png", "T_SF_AK47_N", True)
orm("T_SF_AK47_ORM", sz, ao=A + "AK_Mixed_AO.png", rough=A + "AK_Roughness.png", metal=A + "AK_Metallic.png")

json.dump(done, open(os.path.join(OUT, "textures.json"), "w"), indent=1)
print("textures", len(done))
