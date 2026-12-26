#!/usr/bin/env python3
"""Join the ASM table reader with actual packed PO_Frame/ASM Mac mechanics."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    old='    flags=[';assert source.count(old)==1
    source=source.replace(old,'''    from generate_native_table_storage import generate
    table=out/'NativeTableStorage.c';table.write_text(generate());bind(table)
    units=[table if p.name=='PlayableStorage.c' else p for p in units]
    units.append(ROOT/'src/NativeTableByte.s')
    bind(ROOT/'src/PlayableStorage.c');bind(ROOT/'tools/generate_native_table_storage.py');bind(ROOT/'tools/build_native_table_core_avr.py')
    flags=[''')
    # The candidate uses the same explicit kernel SPI/epoch-retry provider
    # as the native video component. Original C baseline keeps scene_read.
    old="'-DPO_MAC_SEQUENCE_SPI=1','-DPO_SHARED_SCENE_READ=1','-DPO_NATIVE_VIDEO=0',";assert source.count(old)==1
    source=source.replace(old,"'-DPO_MAC_SEQUENCE_SPI=1','-DPO_NATIVE_VIDEO=0',")
    return source

if __name__=='__main__':
    base=ROOT/'tools/build_native_mac_core_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
