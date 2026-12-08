"""
Lot 23: the clouds of the night sky of Dockside, as a gray image of the upper half of the sky (longitude, latitude).

    python Tools/AssetSetup/make_lot23_cloud_texture.py <panorama.hdr> <out.png> [--preview preview.jpg]

The panorama is the day sky of R4 (T_SF_Sky_Veiled, a copy of the HDR "ostrich_road_4k" shipped with the engine),
exported by setup_lot23_weather.py, stage skyexport. Its luminance runs from 0.5 to 0.9 over most of the sky and up to
3 by the sun: kept as it is, the clouds would only be the large glow of the sun. What is kept is its local contrast,
the luminance over its blur (about 8 degrees), which shows the wisps and patches of cloud evenly over the sky.
The ridge of the photograph rises to 14 degrees, and a cloud on it hangs to 30: only the sky over 22 degrees of the
photograph is used, stretched down to 1 degree, so that the overviews have clouds too: their cameras look down by 22
degrees and see the sky only up to 7 degrees (a fade that followed the ridge drew its outline in the clouds; fades from
16, then from 25 down to 3 degrees, left the overviews plain). The clouds dim from 4 degrees to nothing at a third of
a degree, the line of the horizon (from 9 degrees, still too little of them in the 3 degrees of sky of the overviews).

Out: 4096 x 1024, 8 bits, row 0 at the zenith, the last row at the horizon. The material reads it with the direction
of the view (M_SF_CloudLayer).
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage


def read_hdr(path):
    data = open(path, "rb").read()
    end = data.index(b"\n\n")
    rest = data[end + 2:]
    nl = rest.index(b"\n")
    parts = rest[:nl].decode().split()
    height, width = int(parts[1]), int(parts[3])
    body = rest[nl + 1:]
    img = np.zeros((height, width, 4), np.uint8)
    p = 0
    for y in range(height):
        if body[p] == 2 and body[p + 1] == 2 and (body[p + 2] << 8 | body[p + 3]) == width:
            p += 4
            for c in range(4):
                x = 0
                while x < width:
                    n = body[p]
                    p += 1
                    if n > 128:
                        n -= 128
                        img[y, x:x + n, c] = body[p]
                        p += 1
                    else:
                        img[y, x:x + n, c] = np.frombuffer(body[p:p + n], np.uint8)
                        p += n
                    x += n
        else:
            img[y] = np.frombuffer(body[p:p + width * 4], np.uint8).reshape(width, 4)
            p += width * 4
    e = img[..., 3].astype(np.int32)
    f = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0)
    return (img[..., :3].astype(np.float64) * f[..., None]).astype(np.float32)


def main():
    src, out = sys.argv[1], sys.argv[2]
    rgb = read_hdr(src)
    height, width = rgb.shape[:2]
    half = height // 2
    lum = (rgb @ np.array([0.3, 0.59, 0.11], dtype=np.float32))[:half]
    deg = half / 90.0
    # the ridge of each column: the top of the ground of the photograph, climbing from the horizon while it stays dark
    # (under 0.25; a deep blue patch of sky high up is not ground), never over 20 degrees
    sky = lum > 0.25
    ridge = np.full(width, half, dtype=np.float32)
    lowest = half - int(20 * deg)
    for x in range(width):
        y = half
        while y > lowest and not sky[y - 1, x]:
            y -= 1
        ridge[x] = y
    ridge = ndimage.maximum_filter1d(ridge, size=int(3 * deg), mode="wrap")
    # local contrast, the blur wrapping around in longitude; the ground is replaced by the sky over it before the blur,
    # so that the dark ridge does not lift the sky just over it
    filled = lum.copy()
    for x in range(width):
        top = int(ridge[x])
        if top < half:
            filled[top:, x] = lum[max(0, top - int(2 * deg)), x]
    blur = ndimage.gaussian_filter(filled, sigma=(8 * deg, 8 * deg), mode=("nearest", "wrap"))
    clouds = np.clip((filled / np.maximum(blur, 1e-3) - 1.0) * 5.0 + 0.3, 0.0, 1.0)
    # each row of the image takes the row of the photograph at 22 degrees and over: height h shows the height
    # 22 + (h - 1) x 68 / 89 of the photograph, the zenith staying the zenith
    out_deg = (half - 0.5 - np.arange(half, dtype=np.float32)) / deg
    src_deg = 22.0 + np.clip(out_deg - 1.0, 0.0, None) * (68.0 / 89.0)
    src_row = np.clip(np.round(half - 0.5 - src_deg * deg).astype(int), 0, half - 1)
    clouds = clouds[src_row]
    t = np.clip((out_deg - 0.3) / 3.7, 0.0, 1.0)
    clouds *= (t * t * (3.0 - 2.0 * t))[:, None]
    clouds = ndimage.gaussian_filter(clouds, 1.0)
    image = Image.fromarray((clouds * 255.0 + 0.5).astype(np.uint8))
    if image.size != (4096, 1024):
        image = image.resize((4096, 1024), Image.LANCZOS)
    image.save(out)
    print("clouds %s: %dx%d, mean %.2f, quartiles %s, ridge from %.1f to %.1f degrees" % (
        out, image.size[0], image.size[1], clouds.mean(), [round(float(np.percentile(clouds, q)), 2) for q in (25, 50, 75)],
        (half - ridge.max()) / deg, (half - ridge.min()) / deg))
    if "--preview" in sys.argv:
        night = np.array([0.035, 0.05, 0.09])[None, None, :] + clouds[..., None] * np.array([0.10, 0.12, 0.16])[None, None, :]
        Image.fromarray((np.clip(night, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).resize((2048, 512)).save(sys.argv[sys.argv.index("--preview") + 1], quality=88)


if __name__ == "__main__":
    main()
