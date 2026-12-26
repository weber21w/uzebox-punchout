#!/usr/bin/env python3
"""Recheck split/compact ASM transactions against the original portable C."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]

def variant(source,load=False):
    if load:from test_native_row_memo_load_fuzz import variant as previous
    else:from test_native_row_memo_begin_fuzz import variant as previous
    source=previous(source)
    if '#define PO_NativeRowMemoReference_Begin PO_RowMemoUnusedCBegin' not in source:
        old="adapter.write_text('#define PO_NativeRowMemoReference_Load PO_RowMemoUnusedCLoad\\n"
        assert source.count(old)==1
        source=source.replace(old,old+'#define PO_NativeRowMemoReference_Begin PO_RowMemoUnusedCBegin\\n')
    old='    flags=[';assert source.count(old)==1
    source=source.replace(old,'''    from build_native_row_memo_packed import split_begin,split_load
    begin=a.output/'NativeRowMemoBeginPacked.s';begin.write_text(split_begin(bind(ROOT/'src/NativeRowMemoBegin.s').decode()))
    loader=a.output/'NativeRowMemoLoadPacked.s';loader.write_text(split_load(bind(ROOT/'src/NativeRowMemoLoad.s').decode()))
    had_begin=any(p.name=='NativeRowMemoBegin.s' for p in sources)
    sources=[begin if p.name=='NativeRowMemoBegin.s' else loader if p.name=='NativeRowMemoLoad.s' else p for p in sources]
    if not had_begin:sources.append(begin)
    bind(ROOT/'tools/build_native_row_memo_packed.py');bind(ROOT/'tools/test_native_row_memo_packed_protocol.py')
    flags=[''')
    source=source.replace('protocol_is_C_reference=True,','protocol_is_C_reference=True,packed_split_and_compact_ASM=True,')
    return source

if __name__=='__main__':
    load='--load-fuzz' in sys.argv
    if load:sys.argv.remove('--load-fuzz')
    base=ROOT/'tools/test_native_row_memo_spi.py'
    exec(compile(variant(base.read_text(),load),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
