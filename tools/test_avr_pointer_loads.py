#!/usr/bin/env python3
"""Regression for AVR LD/LDD into pointer registers and pointer updates."""
import argparse
import hashlib
import json
from pathlib import Path
from pose_avr_test_cpu import run


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    cases=0
    for name,pair in (('X',26),('Y',28),('Z',30)):
        for offset in ((0,) if name=='X' else (0,1,31,63)):
            for destination in (pair,pair+1,20):
                base=0x1234;target=base+offset;mem=bytearray(65536);mem[target]=0xAB
                operand=name if offset==0 else f'{name}+{offset}'
                registers={pair:base&255,pair+1:base>>8};final={}
                program={0:('ld' if not offset else 'ldd',[f'r{destination}',operand],2,None),2:('ret',[],2,None)}
                _,_,_,writes,reads=run(program,0,mem,0,0,0,0,registers=registers,registers_out=final,
                    preserved_registers=tuple(i for i in range(32) if i!=destination))
                assert final[destination]==0xAB and reads==[target] and not writes
                for reg in (pair,pair+1):
                    if reg!=destination:assert final[reg]==registers[reg]
                cases+=1
        for suffix in ('pre','post'):
            base=0x1234;target=base-1 if suffix=='pre' else base
            mem=bytearray(65536);mem[target]=0xAB;final={}
            operand='-'+name if suffix=='pre' else name+'+'
            program={0:('ld',['r20',operand],2,None),2:('ret',[],2,None)}
            run(program,0,mem,0,0,0,0,registers={pair:base&255,pair+1:base>>8},registers_out=final,
                preserved_registers=tuple(i for i in range(32) if i not in (20,pair,pair+1)))
            assert final[20]==0xAB and final[pair]+256*final[pair+1]==base+(-1 if suffix=='pre' else 1)
            cases+=1
    source=Path(__file__).with_name('pose_avr_test_cpu.py')
    report=dict(passed=True,cases=cases,interpreter_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
