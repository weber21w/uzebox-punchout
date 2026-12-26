#!/usr/bin/env python3
"""Execute the ASM band memo with real live-row inputs, sparse ROM and SPI."""
from pathlib import Path
from test_native_stable_fight_rows_avr import variant as stable_variant,FONT
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=stable_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("ROOT/'build/native-stable-fight-rows-host-v72'", "ROOT/'build/native-physical-fight-rows-host-v73'")
    replace("'NativeFightRowsOverlay.c','NativeSoloMacGuard.c'",
        "'NativeFightRowsMemo.c','NativeFightGlyphMemo.s','NativeSoloMacPhysical.c'")
    source=source.replace('PO_NativeFightRows_Build','PO_NativeFightRows_MemoBuild')
    replace('-u,PO_TableReset', '-u,PO_TableReset,-u,PO_NativeFightRows_MemoBegin')
    old="        assert call('PO_NativeDirectMetadata_Init',{24:state&255,25:state>>8,22:cache&255,23:cache>>8})[0]"
    replace(old,old+"\n        assert call('PO_NativeFightRows_MemoBegin',{24:work&255,25:work>>8,22:448&255,23:448>>8})[0]")
    replace('workspace_bytes=348,', 'workspace_bytes=368,assembly_band_memo=True,mandatory_Begin_per_display=True,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_memo_fight_rows_avr.py',ROOT/'src/NativeFightRowsMemo.h',ROOT/'src/NativeFightRowsOverlay.c',ROOT/'src/NativeSoloMacGuard.c'):bind(path)\n    for path,h in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT))


if __name__=='__main__':main()
