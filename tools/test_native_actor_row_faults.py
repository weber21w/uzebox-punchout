#!/usr/bin/env python3
"""Interrupt executed coordinator/actor PCs, including output-alias scratch."""
from pathlib import Path
from test_native_assembly_row_faults import variant as fault_variant, FONT, EDGE, REFEREE
from test_native_actor_fight_rows_avr import actor_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=actor_variant(fault_variant(source))

    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)

    replace('    recording_coordinator=True;', '''    actor_entry=symbols['PO_NativeActor_Decode']
    actor_sizes=[int(line.split()[1],16) for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
        if line.split()[-1]=='PO_NativeActor_Decode']
    assert len(actor_sizes)==1
    actor_end=actor_entry+actor_sizes[0]
    recording_coordinator=True;''')
    replace('coordinator_entry<=pc<=final_admission:',
            '(coordinator_entry<=pc<=final_admission or actor_entry<=pc<actor_end):')
    replace('    recording_begin=False\n    recording_coordinator=False', '''    # Capture both sides of the legal output/program-scratch overlap.
    # Y80 has no actor classification scratch writes, so interruption must
    # preserve output even when it is inside or partly before work0..15.
    alias_tail_mem=bytes(mem);alias_tail_image=bytes(bus.image)
    first_mem,first_image,first_args=coordinator_contexts[coordinator_entry]
    alias_cases=0
    for offset in (-10,0,1,15,16):
        mem[:]=first_mem;bus=CacheSPI(bytearray(first_image),mem);args=dict(first_args)
        alias_output=work+offset;args[8]=alias_output&255;args[9]=alias_output>>8
        mem[alias_output:alias_output+11]=b'\\xa5'*11
        assert call('PO_NativeFightRows_ActorBuild',args)[0]
        assert mem[alias_output:alias_output+11]==bytes.fromhex(execution_fixtures[0]['output'])
        alias_cases+=1
    mem[:]=alias_tail_mem;bus=CacheSPI(bytearray(alias_tail_image),mem)
    recording_begin=False
    recording_coordinator=False''')
    replace('        assert set(writes)<=allowed,(name,set(writes)-allowed)', '''        if name=='PO_NativeFightRows_ActorBuild':
            result_at=args[8]|args[9]<<8;allowed|=set(range(result_at,result_at+11))
        assert set(writes)<=allowed,(name,set(writes)-allowed)''')
    replace("            mem[output:output+11]=b'\\xa5'*11\n            coordinator_fault=", "            fault_output=args[8]|args[9]<<8;mem[fault_output:fault_output+11]=b'\\xa5'*11\n            coordinator_fault=")
    replace("            assert coordinator_fault_seen and not ok and mem[output:output+11]==b'\\xa5'*11,(pc,event)",
            "            assert coordinator_fault_seen and not ok and mem[fault_output:fault_output+11]==b'\\xa5'*11,(pc,event)")
    replace('coordinator_instruction_boundaries=len(coordinator_contexts),', '''coordinator_instruction_boundaries=sum(coordinator_entry<=pc<=final_admission for pc in coordinator_contexts),
        actor_instruction_boundaries=sum(actor_entry<=pc<actor_end for pc in coordinator_contexts),
        instruction_boundaries=len(coordinator_contexts),output_program_alias_cases=alias_cases,''')
    replace('    for path,h in bindings.items():assert',
            "    bind(ROOT/'tools/test_native_actor_row_faults.py')\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
