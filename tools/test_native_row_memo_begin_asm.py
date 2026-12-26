#!/usr/bin/env python3
"""Execute ASM transaction Begin and Load using the real kernel SPI harness."""
from pathlib import Path
from test_native_row_memo_load_asm import variant as previous
ROOT=Path(__file__).resolve().parents[1]

def variant(source):
    source=previous(source)
    old="adapter.write_text('#define PO_NativeRowMemoReference_Load PO_RowMemoUnusedCLoad\\n"
    new=old+"#define PO_NativeRowMemoReference_Begin PO_RowMemoUnusedCBegin\\n"
    assert source.count(old)==1;source=source.replace(old,new)
    old="sources.append(ROOT/'src/NativeRowMemoLoad.s')"
    new="sources.extend((ROOT/'src/NativeRowMemoLoad.s',ROOT/'src/NativeRowMemoBegin.s'))\n    assert '#define PO_NATIVE_TILE_SHADOW 7962' in bind(ROOT/'src/PunchOutNativeTileStorage.h').decode()\n    bind(ROOT/'tools/test_native_row_memo_begin_asm.py')"
    assert source.count(old)==1;source=source.replace(old,new)
    source=source.replace('cached_row_Load_in_ASM=True,','cached_row_Load_in_ASM=True,transaction_Begin_in_ASM=True,')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_row_memo_spi.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
