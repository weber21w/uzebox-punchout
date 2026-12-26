#!/usr/bin/env python3
"""Interrupt real SPI setup and executed post-mapper group-building PCs."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    source=source.replace('PO_NativeMapperBatch_','PO_NativeFieldBatch_')
    replace('import argparse,hashlib,json,random', 'import argparse,hashlib,json,random,subprocess\nfrom avr_tools import tool')
    replace('    maximum_stack=maximum_clocks=calls=0', '''    entry=symbols['PO_NativeFieldBatch_Begin']
    sizes=[int(line.split()[1],16) for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
        if line.split()[-1]=='PO_NativeFieldBatch_Begin']
    assert len(sizes)==1
    clearing=[pc for pc,(op,args,size,target) in program.items() if entry<=pc<entry+sizes[0]
        and op=='ldi' and args[0]=='r18' and int(args[1],0)==18]
    assert len(clearing)==1
    group_start=clearing[0]-6
    group_end=min(pc for pc,(op,args,size,target) in program.items() if pc>group_start
        and op=='lds' and args[0]=='r18' and int(args[1],0)==symbols['po_epoch']&65535)
    recording_group=True;group_pcs=set();group_fault=None;group_fault_seen=False
    maximum_stack=maximum_clocks=calls=0''')
    replace('    def call(name,args):', '''    def hook(pc,clock,registers,memory):
        nonlocal group_fault_seen
        if recording_group and group_start<=pc<=group_end:group_pcs.add(pc)
        if group_fault and not group_fault_seen and pc==group_fault[0]:
            group_fault_seen=True
            if group_fault[1]=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)
    def call(name,args):''')
    replace('flash=flash,hardware_stack=True,io_read=read,', 'flash=flash,hardware_stack=True,instruction_hook=hook,io_read=read,')
    replace('    transfers=len(bus.reads);', '    recording_group=False\n    transfers=len(bus.reads);')
    replace('    for path in (Path(__file__),', '''    assert group_pcs and group_start in group_pcs and group_end in group_pcs
    group_faults=0
    for pc in sorted(group_pcs):
        for event in ('epoch','close'):
            mem[:]=context;bus=CacheSPI(bytearray(image),mem);group_fault=(pc,event);group_fault_seen=False
            assert not call('PO_NativeFieldBatch_Begin',args)[0] and group_fault_seen and mem[work+428]==0,(pc,event)
            group_fault=None;assert call('PO_NativeFieldBatch_LineHigh',query)[0]==255;group_faults+=1
    bind(ROOT/'tools/test_native_field_begin_faults.py')
    for path in (Path(__file__),''')
    replace('actual_SPI_interruptions=faults,',
        'actual_SPI_interruptions=faults,group_instruction_boundaries=len(group_pcs),actual_group_instruction_interruptions=group_faults,')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_mapper_begin_faults.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
