#!/usr/bin/env python3
"""Select the exact ASM table reader with its unchanged cache footprint."""
from pathlib import Path
from build_native_glyph_load_avr import variant as previous_variant,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    from generate_native_table_storage import generate
    storage=out/'NativeTableStorage.c';storage.write_text(generate());bind(storage)
    sources=[storage if p.name=='PlayableStorage.c' else p for p in sources]
    sources.append(ROOT/'src/NativeTableByte.s')
    bind(ROOT/'src/PlayableStorage.c');bind(ROOT/'tools/generate_native_table_storage.py');bind(ROOT/'tools/build_native_table_byte_avr.py')
    compiler=subprocess.check_output''')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
