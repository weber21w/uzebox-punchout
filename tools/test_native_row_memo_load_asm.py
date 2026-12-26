#!/usr/bin/env python3
"""Execute the ASM cached-row load inside the real-SPI protocol harness."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    old='    flags=[';assert source.count(old)==1
    source=source.replace(old,'''    adapter=a.output/'protocol.c'
    adapter.write_text('#define PO_NativeRowMemoReference_Load PO_RowMemoUnusedCLoad\\n#include "NativeRowMemoProtocolReference.c"\\n');bind(adapter)
    sources=[adapter if p.name=='NativeRowMemoProtocolReference.c' else p for p in sources]
    sources.append(ROOT/'src/NativeRowMemoLoad.s')
    bind(ROOT/'src/NativeRowMemoProtocolReference.c');bind(ROOT/'tools/test_native_row_memo_load_asm.py')
    flags=[''')
    source=source.replace('protocol_is_C_reference=True,','protocol_is_C_reference=True,cached_row_Load_in_ASM=True,')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_row_memo_spi.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
