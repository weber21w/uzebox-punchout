#!/usr/bin/env python3
"""Select the single exact assembly parser for both native glyph catalogs."""
from pathlib import Path
from build_native_dispatch_stream_avr import variant as previous_variant,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    original=bind(ROOT/'src/PunchOutNativeGlyphExtend.c').decode()
    begin=original.index('#define GLYPH_READ');end=original.index('#include "PunchOutNativeGlyphSelect.inc"')+len('#include "PunchOutNativeGlyphSelect.inc"')
    generated=out/'NativeGlyphAsmExtend.c'
    generated.write_text(original[:begin]+'extern u16 PO_NativeGlyph_SelectExtensionAsm(PO_NativeGlyph*);\\n#define select_extension PO_NativeGlyph_SelectExtensionAsm'+original[end:]);bind(generated)
    sources=[generated if p.name=='PunchOutNativeGlyphExtend.c' else p for p in sources if p.name!='PunchOutNativeGlyph.c']
    sources.append(ROOT/'src/NativeGlyphSelect.s')
    bind(ROOT/'tools/build_native_glyph_select_avr.py')
    compiler=subprocess.check_output''')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
        dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
