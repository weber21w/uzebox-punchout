#!/usr/bin/env python3
"""Join exact referee adapters with live glyph/foreground/mapper inputs."""
import json
from pathlib import Path
from test_native_collected_fight_rows import variant as collected_variant,FONT,EDGE
ROOT=Path(__file__).resolve().parents[1]
REFEREE=ROOT/'build/native-referee-font-v76'


def variant(source):
    source=collected_variant(source);loc=json.loads((REFEREE/'locations.json').read_text())
    data=(REFEREE/'referee.bin').read_bytes()[loc['map_base']:loc['map_base']+loc['map_bytes']]
    font_data=(REFEREE/'referee.bin').read_bytes()[loc['font_base']:loc['font_end']]
    backend='''#include "NativeReferee.h"
static const u8 referee_font[]={'''+','.join(map(str,font_data))+'''};
static const u16 referee_bridges[]={'''+','.join(map(str,loc['bridge_words']))+'''};
static const u8 referee_map[]={'''+','.join(map(str,data))+'''};
u8 PO_NativeReferee_Select(u16 glyph,u8 fine,u8 match,PO_NativeRefereeRow *to){
 if(glyph<169 || glyph>214 || fine>7 || match>13 || !to)return 0;
 u16 at=(glyph-169)*2;at=(referee_map[at]|((u16)referee_map[at+1]<<8))-'''+str(loc['map_base'])+'''+fine*4;
 PO_NativeRefereeRow row={referee_map[at]|((u16)referee_map[at+1]<<8),(s8)referee_map[at+2],referee_map[at+3],0};
 if(row.value&32768U){
  at=1564+(u16)match*66+(row.value&32767U)*3;
  row.value=referee_map[at]|((u16)referee_map[at+1]<<8);row.x=(s8)referee_map[at+2];row.span=64;row.spi=1;
 }
 *to=row;return 1;
}
u8 PO_NativeReferee_Clip(PO_NativeRefereeRow *row,u8 limit){
 if(!row || limit>64 || row->spi || row->span>64 || row->value<'''+str(loc['font_base']//2)+''' || row->value>='''+str(loc['font_end']//2)+''')return 255;
 if(limit>=row->span)return 0;
 u16 at=(row->value-'''+str(loc['font_base']//2)+''')*2;u8 skipped=0;
 while(at+1<sizeof(referee_font)){
  u16 op=referee_font[at]|((u16)referee_font[at+1]<<8);
  if((op&0xd208)!=0x8208)break;
  u8 x=(op&7)|((op>>7)&24)|((op>>8)&32);if(x<limit)break;
  if(skipped==35)return 255;++skipped;at+=2;
 }
 if(at+1>=sizeof(referee_font))return 255;
 row->value+=skipped;row->span=limit;return skipped;
}
u16 PO_NativeReferee_BridgePC(u8 skipped){return skipped>35?0:referee_bridges[skipped<3?skipped:3];}
'''
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("'NativeFightRowsEdge.c'", "'NativeFightRowsReferee.c','NativeRefereeGuard.c'")
    replace('u8 ok=PO_NativeFightRows_EdgeBuild(', 'u8 ok=PO_NativeFightRows_RefereeBuild(')
    replace('static PO_NativeRowStorage reader;static u8 work[450];', '''static PO_NativeRowStorage reader;static u8 work[450];
__attribute__((visibility("default"))) u8 adapt(const u8 *raw,u8 origin,u8 scroll,u8 tired,u16 id,u8 x,u8 *out){
 PO_NativeRowProgram program;memcpy(&program,raw,16);PO_NativeRowView view={reader.blank,origin,scroll,tired};PO_NativeDirectRow row;
 if(!PO_NativeReferee_Row(&program,&view,id,x,&row))return 0;
 out[0]=row.id;out[1]=row.id>>8;out[2]=row.id>>16;out[3]=row.id>>24;
 out[4]=row.a;out[5]=row.a>>8;out[6]=row.b;out[7]=row.b>>8;out[8]=row.x;out[9]=row.ax;out[10]=row.bx;return 1;
}
''')
    replace('unsigned char image[131072];volatile u8 po_opponent,po_epoch,po_error;',backend+'unsigned char image[131072];volatile u8 po_opponent,po_epoch,po_error;')
    replace('if(!PO_NativeSoloMac_Find(&reader,key,fg,n,&selected))return 0;', 'if(!PO_NativeReferee_Find(&reader,key,fg,n,&selected))return 0;')
    replace('!PO_NativeSoloMac_Decode(&reader,', '!PO_NativeReferee_Decode(&reader,')
    replace("    edge=report(EDGE/'validation.json');edge_locations=json.loads(bind(EDGE/'locations.json'))",
        "    edge=report(EDGE/'validation.json');edge_locations=json.loads(bind(EDGE/'locations.json'))\n    report(REFEREE/'validation.json')")
    old='        rid,x=fallback;x-=16;origin=key[5] if key[0] or key[1] else key[6]'
    replace(old,old+'''
        if flags&32:
            relative=sx if flags&1 else ax
            left=origin*8+((relative+128)%256-128)+8+176-scroll
            if flags&1:return struct.pack('<IHHBBB',normal,blank,blank,left,88,88)
            return struct.pack('<IHHBBB',rid,'''+str(loc['bridge_words'])+'''[min(sx,3)],bb,x,left,left if sx<3 else 2*(sx-3))''')
    replace('source_collection=True,','exact_referee=True,source_collection=True,')
    replace("    p.add_argument('--fields-per-case',type=int,default=4)",
        "    p.add_argument('--fields-per-case',type=int,default=4)\n    p.add_argument('--all-referee-displays',action='store_true')")
    old="        selected=sorted({0,len(snaps)-1,*[rng.randrange(len(snaps)) for _ in range(max(0,a.fields_per_case-2))]})"
    replace(old,old+'''
        if a.all_referee_displays:
            selected=sorted(set(selected)|{i for i,snap in enumerate(snaps)
                if any(snap[band*32+x]<253 for band in range(17,23) for x in range(8,25))
                or any(snap[1024+24*32+x]<253 for x in range(24,32))})''')
    replace('exact_referee=True,','every_captured_referee_display_included=a.all_referee_displays,exact_referee=True,')
    old="if index==selected[0] and (y in (80,81,82,83,84,85,86,87,88,94,95,96,136,176,216,223) or (match==11 and case['profile']=='pressure')):"
    replace(old,"if (index==selected[0] and (y in (80,81,82,83,84,85,86,87,88,94,95,96,136,176,216,223) or (match==11 and case['profile']=='pressure'))) or key[2] or key[3]:")
    replace('    for path,digest in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_referee_fight_rows.py',ROOT/'src/NativeFightRowsEdge.c'):bind(path)\n    for path,digest in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
