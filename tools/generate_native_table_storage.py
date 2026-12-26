#!/usr/bin/env python3
"""Expose the existing cache state and replace only locate/TableByte with ASM."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def generate():
    s=(ROOT/'src/PlayableStorage.c').read_text()
    replacements={
        'static u16 lo,hi,base;':'u16 lo __attribute__((used,externally_visible));\nu16 hi __attribute__((used,externally_visible));\nu16 base __attribute__((used,externally_visible));',
        'static u8 cached_match=255;':'u8 cached_match __attribute__((used,externally_visible))=255;',
        'static u8 bytes[16],valid;':'u8 bytes[16] __attribute__((used,externally_visible));\nu8 valid __attribute__((used,externally_visible));',
        'static u32 block;':'u32 block __attribute__((used,externally_visible));',
        'static u32 native_map;':'u32 native_map __attribute__((used,externally_visible));',
    }
    for old,new in replacements.items():
        assert s.count(old)==1,old;s=s.replace(old,new)
    start=s.index('/* A table entry encodes');end=s.index('void PO_TableReset(',start);s=s[:start]+s[end:]
    start=s.index('static u32 locate(');end=s.index('\n#if PO_ROM_MAC_MOTION\nu8 PO_MacMotionRead',start);s=s[:start]+s[end:]
    guard='#if !PO_ROM_MAC_MOTION || defined(PO_PACKED_FIGHT_TABLES) || defined(PO_SHARED_SCENE_READ) || defined(PO_PACKED_TABLE_DIRECTORY)\n#error NativeTableByte_requires_the_native_sparse_map_and_kernel_SPI_provider\n#endif\n'
    return guard+s
