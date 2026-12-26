#!/usr/bin/env python3
"""Exercise the real live-row reader after complete source-ID collection.

Original FG64 oracle IDs are mapped through the earlier stable-color repair
and then the explicit full-table source collection. Referee source additions
are present but not selected by this unchanged row producer yet.
"""
from pathlib import Path
from test_native_edge_fight_rows import variant as edge_variant,FONT,EDGE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=edge_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("ROOT/'build/native-stable-foreground-allocated-v72'", "ROOT/'build/native-referee-ready-allocated-v75'")
    replace("            remap=json.loads(bind(a.layouts/f'mapping-{match:02}.json'))['mapping']", """            remap=json.loads(bind(ROOT/f'build/native-stable-foreground-allocated-v72/mapping-{match:02}.json'))['mapping']
            collected=json.loads(bind(a.layouts/f'collection-{match:02}.json'))['mapping']""")
    replace('expected=int(remap.get(str(rid),rid))', 'expected=collected[str(int(remap.get(str(rid),rid)))]')
    replace('static PO_NativeForegroundIndex stable_fg;', '''static PO_NativeForegroundIndex stable_fg;
__attribute__((visibility("default"))) u8 decode_foreground(u8 match,const u8 *key,const u8 *raw,u8 *out){
 PO_NativeForegroundSelection rows[8];
 if(!PO_NativeForegroundFixed_Init(&stable_fg,match))return 0;
 u8 mask=PO_NativeForegroundFixed_Decode(&stable_fg,key,raw,25,rows);
 if(!mask)return 0;
 for(u8 y=0;y<8;++y){out[3*y]=rows[y].record;out[3*y+1]=rows[y].record>>8;out[3*y+2]=rows[y].x;}
 return mask;
}
''')
    replace('static PO_NativeRowStorage reader;static u8 work[450];', '''static PO_NativeRowStorage reader;static u8 work[450];
__attribute__((visibility("default"))) u8 decode_payload(u16 at,u8 size,u8 count,u8 index,u8 *out){
 PO_NativeRowProgram row;
 if(!PO_NativeRowPredict_DecodeStorage(&reader,at,size,count,index,&row))return 0;
 out[0]=row.normal;out[1]=row.normal>>8;out[2]=row.normal>>16;out[3]=row.normal>>24;
 out[4]=row.tired;out[5]=row.tired>>8;out[6]=row.tired>>16;out[7]=row.tired>>24;
 out[8]=row.a;out[9]=row.a>>8;out[10]=row.b;out[11]=row.b>>8;
 out[12]=row.ax;out[13]=row.bx;out[14]=row.sx;out[15]=row.flags;return !reader.error;
}
''')
    replace('fixed_background_edge=True,','source_collection=True,referee_source_images=True,fixed_background_edge=True,')
    replace('    for path,digest in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_collected_fight_rows.py')\n    for path,digest in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE))
