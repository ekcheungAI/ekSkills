"""Download the free wall and road photos (Poly Haven, CC0) and fonts (OFL) this skill uses.   python3 get_assets.py [folder]"""
import json, os, sys, urllib.request
HOME = os.path.abspath(os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("NEON_HOME", os.path.join(os.path.dirname(__file__), "assets"))))
TEX = "asphalt_02 painted_plaster_wall concrete_wall_006 rectangular_facade_tiles long_white_tiles painted_metal_shutter peeling_painted_wall blue_plaster_weathered rusty_painted_metal worn_shutter pavement_02".split()
KIND = {"Diffuse": "diff", "Rough": "rough", "nor_gl": "nor_gl"}


def get(u, p):
    if os.path.exists(p): return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "neon-street-skill"}), timeout=60) as r: b = r.read()
    open(p, "wb").write(b); print(p)


for t in TEX:
    with urllib.request.urlopen(urllib.request.Request(f"https://api.polyhaven.com/files/{t}", headers={"User-Agent": "neon-street-skill"}), timeout=60) as r: f = json.load(r)
    for k, v in KIND.items(): get(f[k]["2k"]["jpg"]["url"], f"{HOME}/dl/tex/{t}/{v}.jpg")

FONTS = {
    "NotoSansHK": "notosanshk/NotoSansHK%5Bwght%5D.ttf",
    "ChironGoRoundTC": "chirongoroundtc/ChironGoRoundTC%5Bwght%5D.ttf",
    "Manrope": "manrope/Manrope%5Bwght%5D.ttf",
}
for name, upstream in FONTS.items():
    get("https://raw.githubusercontent.com/google/fonts/main/ofl/" + upstream,
        f"{HOME}/dl/fonts/{name}.ttf")
