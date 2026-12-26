#!/usr/bin/env python3
"""Run all supported stream partitions through complete native preparations."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_batched_capacities.py'
    source=base.read_text()
    source=source.replace('test_native_fight_prepare_bus.py','test_native_stream_avr.py')
    source=source.replace("len(value['transfer_faults'])==12","len(value['transfer_faults'])==14")
    source=source.replace('transfer_failures=300','transfer_failures=350')
    source=source.replace('    bind(Path(__file__))',"    bind(Path(__file__));bind(ROOT/'tools/test_native_stream_capacities.py')")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
