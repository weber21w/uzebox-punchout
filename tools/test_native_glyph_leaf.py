#!/usr/bin/env python3
"""Compare the blank leaf and parser with original C, including stack/IO proof."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    template={};images=', '    leaf_blank_calls=leaf_invalid_calls=0\n    template={};images=')
    replace('        nonlocal faults\n','        nonlocal faults,leaf_blank_calls,leaf_invalid_calls\n')
    old='use=[at for at in writes if at>=0xf00];stacks[index]=max(stacks[index],4352-min(use) if use else 0);clocks[index]+=cost'
    replace(old,old+'''
            if index==1 and entry in ('PO_NativeGlyph_Select','PO_NativeGlyph_SelectExtensionAsm'):
                value=final[24]|final[25]<<8
                g=mem[G:G+9]
                valid=(args[24]|args[25]<<8) and int.from_bytes(g[:2],'little') and int.from_bytes(g[2:4],'little') and g[4]<=17 and g[5]<=3 and g[6]<=1 and g[7]<=1
                if not value:
                    assert not use and not bus.reads and g[8]==g[4]
                    leaf_blank_calls+=1
                elif not valid:
                    assert value==65535 and not use and not bus.reads
                    leaf_invalid_calls+=1''')
    replace('            args={24:G&255,25:G>>8}', '''            args={24:G&255,25:G>>8}
            if label=='null-glyph':args={24:0,25:0}''')
    old="    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py'"
    replace(old,'''    # Every legal strip count, catalog, actor, bank and incoming latch;
    # blank palette bytes are deliberately valid and invalid but unused.
    for n in range(18):
        for mode in (0,1):
            for actor in (0,1):
                for bank in range(4):
                    for high in (0,1):
                        for pattern in ((253,),(254,),(255,),(253,254,255)):
                            tiles=bytes(pattern[i%len(pattern)] for i in range(n))
                            for palette in (3,7):
                                rawcase(11,mode,(actor,bank,high,tiles,bytes((palette,))*n),'blank-leaf')
    q=(0,1,0,bytes((255,))*8,bytes((7,))*8)
    for patch in ((0,0),(2,0),(4,18),(4,255),(5,4),(5,255),(6,2),(6,255),(7,2),(7,255)):
        for mode in (0,1):rawcase(11,mode,q,'blank-invalid',patch)
    for mode in (0,1):
        case(11,mode,struct.pack('<HHBBBBB',WORK,WORK+17,8,1,0,0,37),bytes((255,))*17+bytes((7,))*17,'null-glyph')
    bind(ROOT/'tools/test_native_glyph_leaf.py')
'''+old)
    replace('cases=sum(counts.values()),cases_by_kind=',
            'leaf_blank_calls=leaf_blank_calls,leaf_invalid_calls=leaf_invalid_calls,leaf_zero_stack_and_IO_verified=True,cases=sum(counts.values()),cases_by_kind=')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_glyph_select_asm.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
