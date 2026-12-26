#!/usr/bin/env python3
"""Measure instruction ownership in the existing packed SPI movement suite."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    visited = set()', '''    functions=[]
    for line in subprocess.check_output([tool('avr-readelf'),'-sW',str(elf)],text=True).splitlines():
        row=line.split()
        if len(row)>=8 and row[3]=='FUNC' and int(row[2]):
            functions.append((int(row[1],16),int(row[2]),row[-1]))
    owners={}
    for pc in program:
        names=sorted(name for start,size,name in functions if start<=pc<start+size)
        owners[pc]=names[0] if names else 'kernel_SPI_or_libgcc'
    costs={};last_instruction=None
    def instruction(pc,clock,registers,memory):
        nonlocal last_instruction
        if last_instruction is not None:
            name,previous=last_instruction
            costs[name]=costs.get(name,0)+clock-previous
        last_instruction=(owners[pc],clock)
    visited = set()''')
    replace('        nonlocal transfers,retries,minimum_SPI_read_gap',
            '        nonlocal transfers,retries,minimum_SPI_read_gap,last_instruction')
    replace('        final = {}\n        _,clocks,_,writes,reads = run(',
        '        final = {}\n        last_instruction=None\n        _,clocks,_,writes,reads = run(')
    replace('            io_read=receive,io_write=lambda address,value,clock:bus.write(address,value,origin+clock))',
        '''            io_read=receive,io_write=lambda address,value,clock:bus.write(address,value,origin+clock),
            instruction_hook=instruction if entry=='PO_NativePackedMac_Frame' else None)
        if last_instruction is not None:
            name,previous=last_instruction
            costs[name]=costs.get(name,0)+clocks-previous''')
    replace('    result = dict(passed=True,',
        "    bind(ROOT/'tools/profile_native_mac_sequence.py')\n    result = dict(candidate_instruction_costs=costs,passed=True,")
    replace('    print(json.dumps(stats,indent=2))',
        '    print(json.dumps(stats,indent=2))\n    print(sorted(costs.items(),key=lambda item:-item[1]))')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_mac_packed_movement_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
