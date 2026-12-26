#!/usr/bin/env python3
"""Interrupt every captured-success PC of the assembly conversion path."""
from pathlib import Path
from test_native_field_row_faults import variant as field_fault_variant,FONT,EDGE,REFEREE
from test_native_placed_fight_rows_avr import placed_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=placed_variant(field_fault_variant(source))
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    recording_coordinator=True;', '''    conversion_entry=symbols['PO_NativeActor_Row']
    conversion_sizes=[int(line.split()[1],16) for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
        if line.split()[-1]=='PO_NativeActor_Row']
    assert len(conversion_sizes)==1
    conversion_end=conversion_entry+conversion_sizes[0]
    recording_coordinator=True;''')
    replace('(coordinator_entry<=pc<=final_admission or actor_entry<=pc<actor_end or fg_entry<=pc<fg_end):',
        '(coordinator_entry<=pc<=final_admission or actor_entry<=pc<actor_end or fg_entry<=pc<fg_end or conversion_entry<=pc<conversion_end):')
    replace('instruction_boundaries=len(coordinator_contexts),',
        'conversion_instruction_boundaries=sum(conversion_entry<=pc<conversion_end for pc in coordinator_contexts),instruction_boundaries=len(coordinator_contexts),')
    replace('    for path,h in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_placed_row_faults.py')\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
