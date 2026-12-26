#!/usr/bin/env python3
"""Measure actual SPI transfers and their serial hardware floor in native prep."""
from pathlib import Path
from test_native_fight_prepare_avr import variant as prepare_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=prepare_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('\n    markers={};profile=Counter();before_consume=None;foreground_stores=[]',
        '\n    markers={};profile=Counter();before_consume=None;foreground_stores=[];bus_traffic=Counter()')
    replace('nonlocal clock,maximum_stack,fault_seen,markers,profile,before_consume,foreground_stores',
        'nonlocal clock,maximum_stack,fault_seen,markers,profile,before_consume,foreground_stores,bus_traffic')
    replace('        read_count=len(bus.reads);write_count=len(bus.stores)',
        '        read_count=len(bus.reads);write_count=len(bus.stores)\n        root_reads=read_count;root_writes=write_count\n        if name=="PO_NativeFightPrepare_Run":bus_traffic=Counter()')
    replace('            bus.write(at,value,origin+cycle)', '''            if name=='PO_NativeFightPrepare_Run' and at==0x4e:
                bus_traffic['transfers']+=1
                if bus.phase==0:bus_traffic['write_commands' if value==2 else 'read_commands']+=1
            bus.write(at,value,origin+cycle)''')
    replace('        clock+=clocks+32', '''        if name=='PO_NativeFightPrepare_Run':
            bus_traffic['payload_reads']=len(bus.reads)-root_reads
            bus_traffic['payload_writes']=len(bus.stores)-root_writes
            assert bus_traffic['transfers']==bus_traffic['payload_reads']+bus_traffic['payload_writes']+4*(bus_traffic['read_commands']+bus_traffic['write_commands'])
            bus_traffic['serial_hardware_floor_clocks']=16*bus_traffic['transfers']
            assert bus_traffic['serial_hardware_floor_clocks']<=clocks
        clock+=clocks+32''')
    replace('prepare_clocks=prepare_clocks,entry_clocks=',
        'SPI_traffic=dict(bus_traffic),prepare_clocks=prepare_clocks,entry_clocks=')
    replace('    for path,digest in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_fight_prepare_bus.py')\n    for path,digest in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
