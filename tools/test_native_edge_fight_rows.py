#!/usr/bin/env python3
"""Join the exact background-edge producer with actual FG64/live ROM inputs."""
import json
from pathlib import Path
from test_native_physical_fight_rows import variant as physical_variant,FONT
ROOT=Path(__file__).resolve().parents[1]
EDGE=ROOT/'build/native-fight-edge-font-v74'


def variant(source):
    source=physical_variant(source);loc=json.loads((EDGE/'locations.json').read_text())
    backend='''#include "NativeFightEdge.h"
static const u8 edge_contrast[]={'''+','.join(map(str,loc['contrasts']))+'''};
static const u16 edge_roots[]={'''+','.join(map(str,loc['roots']))+'''};
u16 PO_NativeFightEdge_Select(u8 match,u8 y,u8 scroll,u8 bank){
 if(match>13 || y<80 || y>=88 || bank>3)return 0;
 if(scroll<160 || scroll>=184)return '''+str(loc['blank'])+''';
 u16 at=scroll<176?((u16)edge_contrast[match]*16+scroll-160)*8+y-80:
  256+(((u16)edge_contrast[match]*4+bank)*8+scroll-176)*8+y-80;
 return edge_roots[at];
}
'''
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("'NativeFightRowsOverlay.c'", "'NativeFightRowsEdge.c'")
    replace('unsigned char image[131072];volatile u8 po_opponent,po_epoch,po_error;',backend+'unsigned char image[131072];volatile u8 po_opponent,po_epoch,po_error;')
    replace('u8 ok=PO_NativeFightRows_Build(', 'u8 ok=PO_NativeFightRows_EdgeBuild(')
    replace("    captures=report(a.captures/'validation.json');allocation=report(a.layouts/'validation.json')",
        "    captures=report(a.captures/'validation.json');allocation=report(a.layouts/'validation.json')\n    edge=report(EDGE/'validation.json');edge_locations=json.loads(bind(EDGE/'locations.json'))\n    from build_native_fight_edge import index as edge_index")
    old="                        assert bytes(debug)==key and bytes(output)==expected_row(bytes(raw),key,scroll,tired,fallback),(match,index,y,'row bytes')"
    replace(old,"""                        expected=bytearray(expected_row(bytes(raw),key,scroll,tired,fallback))
                        if y<88:
                            at=edge_index(edge_locations['contrasts'][match],scroll,m['high_fe'] if trace[y][0] else 0,y&7)
                            pc=edge_locations['blank'] if at is None else edge_locations['roots'][at]
                            expected[4:6]=pc.to_bytes(2,'little');expected[9]=0
                        assert bytes(debug)==key and bytes(output)==expected,(match,index,y,'row bytes')""")
    replace('y in (88,94,95,96,136,176,216,223)', 'y in (80,81,82,83,84,85,86,87,88,94,95,96,136,176,216,223)')
    replace('stable_foreground=True,','fixed_background_edge=True,stable_foreground=True,')
    replace('    for path,digest in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_edge_fight_rows.py',ROOT/'tools/build_native_fight_edge.py',ROOT/'src/NativeFightRows.c',ROOT/'src/NativeFightRowsOverlay.c'):bind(path)\n    for path,digest in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE))


if __name__=='__main__':main()
