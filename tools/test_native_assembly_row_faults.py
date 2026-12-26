#!/usr/bin/env python3
"""Interrupt each captured-success coordinator PC before final admission.

Final output is private, as in the original C producer. This tests invalidation
before its final admission check, not frontend publication or nested IRQ timing.
"""
from pathlib import Path
from test_native_assembly_fight_rows_avr import variant as assembly_variant, FONT, EDGE, REFEREE

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    source = assembly_variant(source)

    def replace(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)

    replace('    row_max=0;mapper_fault=None;mapper_fault_seen=False', '''    coordinator_entry=symbols['PO_NativeFightRows_AssemblyBuild']
    sizes=[int(line.split()[1],16) for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
        if line.split()[-1]=='PO_NativeFightRows_AssemblyBuild']
    assert len(sizes)==1
    coordinator_end=coordinator_entry+sizes[0]
    admission_loads=[pc for pc,(op,args,size,target) in program.items()
        if coordinator_entry<=pc<coordinator_end and op=='lds' and args[0]=='r24'
        and int(args[1],0)==symbols['po_native_prepare_open']&65535]
    assert len(admission_loads)==3
    final_admission=max(admission_loads)
    recording_coordinator=True;coordinator_context=None;coordinator_contexts={}
    coordinator_fault=None;coordinator_fault_seen=False
    row_max=0;mapper_fault=None;mapper_fault_seen=False''')
    replace('        nonlocal edge_fault_seen,ref_fault_seen,clip_fault_seen,profile_last,mapper_fault_seen', '''        nonlocal edge_fault_seen,ref_fault_seen,clip_fault_seen,profile_last,mapper_fault_seen,coordinator_fault_seen
        if recording_coordinator and coordinator_context is not None and coordinator_entry<=pc<=final_admission:
            coordinator_contexts.setdefault(pc,coordinator_context)
        if coordinator_fault and not coordinator_fault_seen and pc==coordinator_fault[0]:
            coordinator_fault_seen=True
            if coordinator_fault[1]=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)''')
    replace('        nonlocal maxstack,maximum,minimum_gap,profiling,profile_last,profile_calls,row_max', '''        nonlocal maxstack,maximum,minimum_gap,profiling,profile_last,profile_calls,row_max,coordinator_context
        if recording_coordinator and name=='PO_NativeFightRows_AssemblyBuild':
            coordinator_context=(bytes(mem),bytes(bus.image),dict(args))''')
    replace('    recording_begin=False\n    assert ref_context is not None', '''    recording_begin=False
    recording_coordinator=False
    tail_c=dict(c);tail_mem=bytes(mem);tail_image=bytes(bus.image)
    coordinator_faults=0;c=dict(c,sweep=0)
    assert coordinator_contexts and coordinator_entry in coordinator_contexts and final_admission in coordinator_contexts
    for number,(pc,context) in enumerate(sorted(coordinator_contexts.items())):
        for event in ('epoch','close'):
            before,image,args=context;mem[:]=before;bus=CacheSPI(bytearray(image),mem)
            mem[output:output+11]=b'\\xa5'*11
            coordinator_fault=(pc,event);coordinator_fault_seen=False
            ok,_=call('PO_NativeFightRows_AssemblyBuild',args)
            assert coordinator_fault_seen and not ok and mem[output:output+11]==b'\\xa5'*11,(pc,event)
            assert bytes(bus.image)==image
            coordinator_fault=None;coordinator_faults+=1
        if number%100==0:print('PASS coordinator instruction boundaries',number+1,flush=True)
    c=tail_c;mem[:]=tail_mem;bus=CacheSPI(bytearray(tail_image),mem)
    assert ref_context is not None''')
    replace('assembly_row_coordinator=True,', '''assembly_row_coordinator=True,
        coordinator_instruction_boundaries=len(coordinator_contexts),
        coordinator_epoch_and_close_faults=coordinator_faults,
        interrupted_before_final_admission_rejects_atomically=True,
        frontend_publication_and_nested_IRQ_verified=False,''')
    replace('    for path,h in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_assembly_row_faults.py')\n    for path,h in bindings.items():assert")
    return source


if __name__ == '__main__':
    base = ROOT / 'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()), str(base), 'exec'),
         dict(__name__='__main__', __file__=str(base), FONT=FONT, EDGE=EDGE, REFEREE=REFEREE))
