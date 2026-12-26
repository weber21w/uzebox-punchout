#!/usr/bin/env python3
"""Repeat the live-row oracle with the exact guarded solo-Mac overlay."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FONT=ROOT/'build/native-solo-mac-font-v71'


def variant(source):
    manifest=json.loads((FONT/'validation.json').read_text());assert manifest['passed']
    loc=json.loads((FONT/'locations.json').read_text());raw=(FONT/'solo.bin').read_bytes()
    data=raw[loc['map_base']:loc['map_base']+loc['map_bytes']]
    assert len(data)==loc['map_bytes']
    backend='''#include "NativeSoloMac.h"
static const u8 solo_map[]={'''+','.join(map(str,data))+'''};
u8 PO_NativeSoloMac_Select(u16 glyph,u8 fine,PO_NativeSoloMacRow *to){
 if(!glyph || glyph>243 || fine>7 || !to)return 0;
 u16 at=solo_map[glyph*2]|((u16)solo_map[glyph*2+1]<<8);
 if(!at)return 0;
 at-='''+str(loc['map_base'])+''';u8 width=solo_map[at++];at+=(u16)fine*3;
 u16 pc=solo_map[at]|((u16)solo_map[at+1]<<8);
 PO_NativeSoloMacRow row={pc,solo_map[at+2],width,(pc>>14)&1};*to=row;return 1;
}
u16 PO_NativeSoloMac_BridgePC(void){return '''+str(loc['bridge_word'])+''';}
'''
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("'NativeFightRows.c','NativeMapperBackground.c','PunchOutNativeMapper.c'",
        "'NativeFightRowsOverlay.c','NativeSoloMacGuard.c','NativeMapperBackground.c','PunchOutNativeMapper.c'")
    replace("captures=report(a.captures/'validation.json');allocation=report(a.layouts/'validation.json')",
        "captures=report(a.captures/'validation.json');allocation=report(a.layouts/'validation.json')\n    report(FONT/'validation.json')")
    replace('unsigned char image[131072];volatile u8 po_opponent,po_epoch,po_error;',
        backend+'unsigned char image[131072];volatile u8 po_opponent,po_epoch,po_error;')
    replace('if(!PO_NativeRowExtended_Find(&reader,key,fg,n,&selected))return 0;',
        'if(!PO_NativeSoloMac_Find(&reader,key,fg,n,&selected))return 0;')
    replace('!PO_NativeRowPredict_DecodeStorage(&reader,', '!PO_NativeSoloMac_Decode(&reader,')
    replace('rid,x=fallback;origin=', 'rid,x=fallback;x-=16;origin=')
    replace("fg=bytes((match,scroll))+fg if fg else b''", "fg=bytes((match,scroll))+fg")
    replace('host_joined_mapper_glyph_priority_lookup=True,',
        'solo_Mac_overlay=True,base_metadata_unchanged=True,host_joined_mapper_glyph_priority_lookup=True,')
    replace('    for path,digest in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_fight_rows_overlay.py',ROOT/'src/NativeFightRows.c'):bind(path)\n    for path,digest in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows.py'
    source=variant(base.read_text())
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT))


if __name__=='__main__':main()
