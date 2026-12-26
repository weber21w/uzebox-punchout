#!/usr/bin/env python3
"""Select physical glyph shadow/palette loading in assembly."""
from pathlib import Path
from build_native_glyph_leaf_avr import variant as previous_variant,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    sources=[ROOT/'src/NativeGlyphLoad.s' if p.name=='PunchOutNativeGlyphBand.c' else p for p in sources]
    bind(ROOT/'src/PunchOutNativeGlyphBand.c');bind(ROOT/'tools/build_native_glyph_load_avr.py')
    compiler=subprocess.check_output''')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
