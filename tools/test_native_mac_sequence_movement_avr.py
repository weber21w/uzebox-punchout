#!/usr/bin/env python3
"""Run packed SPI/ROM movement with the complete assembly Mac sequence."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    source=source.replace('PO_NativePackedMac_Frame','PO_NativePackedMacSequence_MacFrame')
    replace("'NativeMacPackedInputABI.s','NativePackedMacFrame.s',",
            "'NativeMacPackedInputABI.s','NativePackedMacSequenceFrame.s','NativePackedMacSequence.s',")
    replace('-u,PO_TableReset,-u,PO_TableByte\'', '-u,PO_TableReset,-u,PO_TableByte,-u,PO_MacSequence_Frame\'')
    replace('    visited = set()', '''    sequence_sizes=[int(line.split()[1],16) for line in
        subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
        if line.split()[-1]=='PO_NativePackedMacSequence_MacFrame']
    assert len(sequence_sizes)==1
    assert any(symbols['PO_NativePackedMacSequence_MacFrame']<=pc<symbols['PO_NativePackedMacSequence_MacFrame']+sequence_sizes[0]
        and op in ('call','rcall') and target==symbols['PO_NativePackedMacSequence_Frame']
        for pc,(op,operands,width,target) in program.items())
    visited = set()''')
    replace('    for path,digest in bindings.items():', '''    for path in (ROOT/'tools/test_native_mac_sequence_movement_avr.py',
                 ROOT/'src/NativePackedMacFrame.s',ROOT/'src/NativePackedMacSequence.h'):
        bind(path)
    for path,digest in bindings.items():''')
    replace('assembly_packed_MacFrame=True,','assembly_packed_MacFrame=True,complete_assembly_Mac_sequence=True,')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_mac_packed_movement_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
