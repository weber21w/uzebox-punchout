#!/usr/bin/env python3
"""Select exact ASM metadata lookup in the actual paired CF01 renderer."""
from pathlib import Path
from build_native_field_reuse_asm_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]
def variant(source):
    source=previous(source)
    before='    compiler=subprocess.check_output';assert source.count(before)==1
    source=source.replace(before,'''    sources=[ROOT/'src/NativeRowLookup.s' if p.name=='PunchOutNativeRowLookup.c' else p for p in sources if p.name!='PunchOutNativeRowExtended.c']
    bind(ROOT/'tools/build_native_row_lookup_avr.py')
    shim.write_text(shim.read_text()+'\\n#include "PunchOutNativeRowLookup.h"\\n#include <stddef.h>\\n_Static_assert(sizeof(PO_NativeRowStorage)==28 && offsetof(PO_NativeRowStorage,classes)==14 && offsetof(PO_NativeRowStorage,logical_size)==12 && offsetof(PO_NativeRowStorage,match)==23 && offsetof(PO_NativeRowStorage,keys)==24 && offsetof(PO_NativeRowStorage,error)==27 && sizeof(PO_NativeRowSelection)==7,"lookup ASM ABI");\\n')
    compiler=subprocess.check_output''')
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
