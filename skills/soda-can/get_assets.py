"""Download the studio reflection picture (Poly Haven, CC0) and the fonts (OFL) this skill uses.   python3 get_assets.py [folder]"""
import json, os, sys, urllib.request
HOME = os.path.abspath(os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SODA_HOME", os.path.join(os.path.dirname(__file__), "assets"))))
F = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONTS = {"Chango-Regular": "chango/Chango-Regular.ttf", "Manrope": "manrope/Manrope%5Bwght%5D.ttf", "JetBrainsMono": "jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf"}


def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "soda-can-skill"}), timeout=60) as r: return r.read()


def get(u, p):
    if os.path.exists(p): return
    b = fetch(u); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(b); print(p, len(b))


for name, path in FONTS.items(): get(F + path, f"{HOME}/fonts/{name}.ttf")
get(json.loads(fetch("https://api.polyhaven.com/files/studio_small_08"))["hdri"]["1k"]["hdr"]["url"], f"{HOME}/dl/studio_small_08/studio.hdr")
