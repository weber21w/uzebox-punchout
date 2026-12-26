#!/usr/bin/env python3
"""Join the overlay producer with an actual FG64 resolver on stable images."""
from pathlib import Path
from test_native_fight_rows_overlay import variant as overlay_variant,FONT
ROOT=Path(__file__).resolve().parents[1]

FG_HOST='''
#include "PunchOutNativeForegroundFixed.h"
static PO_NativeForegroundIndex stable_fg;
__attribute__((visibility("default"))) u8 foreground_frame(const u8 *oam,u8 height,
 u8 low,u8 high,u8 match,u8 scroll,u8 *out){
 PO_NativeRowSource source={oam,80,height,low,high,match,scroll};u8 key[249];
 if(!PO_NativeForegroundFixed_Init(&stable_fg,match))return 0;
 for(u8 y=80;y<224;++y){
  source.y=y;u16 n=PO_NativeForeground_Key(&source,key,249);if(n==65535)return 0;
  PO_NativeForegroundSelection values[8],selected={stable_fg.zero,88};
  if(n){u8 mask=PO_NativeForegroundFixed_FindReference(&stable_fg,key,n,values);
   if(!(mask&(1<<(y&7))))return 0;selected=values[y&7];}
  *out++=selected.record;*out++=selected.record>>8;*out++=selected.x;
 }
 return 1;
}
'''


def variant(source):
    source=overlay_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("ROOT/'build/native-foreground-cache-allocated-v67'", "ROOT/'build/native-stable-foreground-allocated-v72'")
    replace("'NativePairCommands.c')]", "'NativePairCommands.c','PunchOutNativeForegroundFixed.c','PunchOutNativeForegroundFixedDecode.c','PunchOutNativeForegroundFixedReference.c','NativeForegroundVectorFindSupport.c','PunchOutNativeForeground.c')]")
    replace('static PO_NativeRowStorage reader;static u8 work[450];',
        'static PO_NativeRowStorage reader;static u8 work[450];'+FG_HOST)
    replace("    lib.debug.argtypes=[ptr,ptr]", "    lib.debug.argtypes=[ptr,ptr]\n    lib.foreground_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];lib.foreground_frame.restype=C.c_ubyte")
    old="            table=(C.c_ubyte*432)();assert scalar.reference_frame(oam_buffer,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll'],table)"
    new=old+'''
            stable_table=(C.c_ubyte*432)();assert lib.foreground_frame(oam_buffer,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll'],stable_table)
            remap=json.loads(bind(a.layouts/f'mapping-{match:02}.json'))['mapping']
            for off in range(0,432,3):
                rid=table[off]|(table[off+1]<<8);expected=int(remap.get(str(rid),rid))
                assert stable_table[off]==expected&255 and stable_table[off+1]==expected>>8 and stable_table[off+2]==table[off+2]
            table=stable_table'''
    replace(old,new)
    replace('solo_Mac_overlay=True,', 'stable_foreground=True,actual_FG64_resolver=True,solo_Mac_overlay=True,')
    replace('    for path,digest in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_stable_fight_rows.py')\n    for path,digest in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT))


if __name__=='__main__':main()
