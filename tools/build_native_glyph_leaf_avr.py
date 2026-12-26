#!/usr/bin/env python3
"""Select the exact no-frame blank glyph path and shared assembly parser."""
from pathlib import Path
from build_native_glyph_select_avr import variant as previous_variant,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    sources=[ROOT/'src/NativeGlyphSelectLeaf.s' if p.name=='NativeGlyphSelect.s' else p for p in sources]
    bind(ROOT/'src/NativeGlyphSelect.s');bind(ROOT/'tools/generate_native_glyph_leaf.py')
    bind(ROOT/'tools/build_native_glyph_leaf_avr.py')
    compiler=subprocess.check_output''')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
        dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
