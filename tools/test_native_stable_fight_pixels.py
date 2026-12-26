#!/usr/bin/env python3
"""Compare actual stable-FG64 source rows plus executed fonts to ROM displays."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("host=ROOT/'build/native-fight-rows-overlay-host-v71'", "host=ROOT/'build/native-stable-fight-rows-host-v72'")
    source=source.replace("build/native-foreground-cache-allocated-v67/", "build/native-stable-foreground-allocated-v72/")
    replace("    lib.produce.argtypes=[ptr,ptr,C.c_uint16,C.c_ubyte,ptr];lib.produce.restype=C.c_ubyte",
        "    lib.produce.argtypes=[ptr,ptr,C.c_uint16,C.c_ubyte,ptr];lib.produce.restype=C.c_ubyte\n    lib.foreground_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];lib.foreground_frame.restype=C.c_ubyte")
    old="            table=(C.c_ubyte*432)();assert scalar.reference_frame(array(oam),height,m['low_fe'],m['high_fe'],matched,m['bottom_scroll'],table)"
    replace(old,old+'''
            stable_table=(C.c_ubyte*432)();assert lib.foreground_frame(array(oam),height,m['low_fe'],m['high_fe'],matched,m['bottom_scroll'],stable_table)
            remap=json.loads(bind(ROOT/f'build/native-stable-foreground-allocated-v72/mapping-{matched:02}.json'))['mapping']
            for off in range(0,432,3):
                rid=table[off]|(table[off+1]<<8);expected=int(remap.get(str(rid),rid))
                assert stable_table[off]==expected&255 and stable_table[off+1]==expected>>8 and stable_table[off+2]==table[off+2]
            table=stable_table''')
    replace('diagnostic_complete=True,', 'stable_foreground=True,actual_FG64_source_provider=True,diagnostic_complete=True,')
    replace('    for path,h in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_stable_fight_pixels.py')\n    for path,h in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_solo_mac_pixels.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))


if __name__=='__main__':main()
