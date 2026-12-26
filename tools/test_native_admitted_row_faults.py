#!/usr/bin/env python3
"""Interrupt captured-success actor admission and all existing row phases."""
from pathlib import Path
from test_native_placed_row_faults import variant as placed_fault_variant,FONT,EDGE,REFEREE
from test_native_admitted_fight_rows_avr import admitted_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=admitted_variant(placed_fault_variant(source))
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    recording_coordinator=True;', '''    find_entry=symbols['PO_NativeActor_Find']
    find_sizes=[int(line.split()[1],16) for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
        if line.split()[-1]=='PO_NativeActor_Find']
    assert len(find_sizes)==1
    find_end=find_entry+find_sizes[0]
    recording_coordinator=True;''')
    replace('(coordinator_entry<=pc<=final_admission or actor_entry<=pc<actor_end or fg_entry<=pc<fg_end or conversion_entry<=pc<conversion_end):',
        '(coordinator_entry<=pc<=final_admission or actor_entry<=pc<actor_end or fg_entry<=pc<fg_end or conversion_entry<=pc<conversion_end or find_entry<=pc<find_end):')
    replace('instruction_boundaries=len(coordinator_contexts),',
        'admission_instruction_boundaries=sum(find_entry<=pc<find_end for pc in coordinator_contexts),instruction_boundaries=len(coordinator_contexts),')
    replace('    for path,h in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_admitted_row_faults.py')\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
