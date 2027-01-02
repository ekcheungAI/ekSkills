"""Cut full OFL fonts down to one bold weight for Blender. usage: python fonts.py <download dir> <out dir>"""
import sys, os
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset
src, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)
TEXT = "霧港旅館紅傘茶餐廳夜雨跌打滿燈酒樓三更糖水月巷理髮八步藥房長雨大押子時粥麵的士冰室涼茶雲吞海味五金雜貨文具眼鏡麻雀押"
TEXT += "".join(map(chr, range(32, 127))) + "·→✓"
for name, wght in (("NotoSansHK", 800), ("ChironGoRoundTC", 600), ("Manrope", 800)):
    f = TTFont(f"{src}/{name}.ttf")
    opt = subset.Options(); opt.layout_features = []; opt.notdef_outline = True
    s = subset.Subsetter(opt); s.populate(text=TEXT); s.subset(f)
    if wght: f = instancer.instantiateVariableFont(f, {"wght": wght})
    missing = [c for c in TEXT if ord(c) not in f.getBestCmap()]
    f.save(f"{out}/{name}.ttf"); print(name, "missing:", "".join(missing) or "none")
