#!/usr/bin/env python3
"""Interrupt captured-success foreground/coordinator/decoder instruction PCs."""
from pathlib import Path
from test_native_actor_row_faults import variant as actor_fault_variant,FONT,EDGE,REFEREE
from test_native_field_fight_rows_avr import field_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=field_variant(actor_fault_variant(source))
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    recording_coordinator=True;', '''    fg_entry=symbols['PO_NativeFieldForeground']
    fg_sizes=[int(line.split()[1],16) for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines()
        if line.split()[-1]=='PO_NativeFieldForeground']
    assert len(fg_sizes)==1
    fg_end=fg_entry+fg_sizes[0]
    recording_coordinator=True;''')
    replace('(coordinator_entry<=pc<=final_admission or actor_entry<=pc<actor_end):',
        '(coordinator_entry<=pc<=final_admission or actor_entry<=pc<actor_end or fg_entry<=pc<fg_end):')
    replace('instruction_boundaries=len(coordinator_contexts),',
        'foreground_instruction_boundaries=sum(fg_entry<=pc<fg_end for pc in coordinator_contexts),instruction_boundaries=len(coordinator_contexts),')
    replace('    for path,h in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_field_row_faults.py')\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
