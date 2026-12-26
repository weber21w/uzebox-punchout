#!/usr/bin/env python3
"""Derive the stream callback's unchanged FG input and checked plan initializer."""
import argparse
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def layout(capacity):
    units=capacity//10
    options=[(144+(152+units-1)//units,0,(units<<3)|7)]
    for log in range(7):
        count=1<<log;reserved=count*3;units=(capacity-reserved)//10
        if units>0:options.append(((144+count-1)//count+(152+units-1)//units,reserved,(units<<3)|log))
    return min(options)[2]


def generate():
    source=(ROOT/'src/NativeFightPlanVisit.s').read_text()
    source=source.replace('PO_NativeFightPlan_VisitAsm','PO_NativeFightStream_VisitAsm')
    begin=source.index('.Lvisit_output:\n');end=source.index('/* IO admission checks',begin)
    source=source[:begin]+'''.Lvisit_output:
 movw r24,r12
 movw r22,r16
 call PO_NativeDirectCommands_Push
 tst r24
 breq .Lstream_command_error
 plan_window .Lstream_command_error
 movw r30,r14
 ldd r24,Z+9
 inc r24
 std Z+9,r24
 rjmp .Lvisit_good
.Lstream_command_error:
 ldi r24,6
 rjmp .Lvisit_fail

'''+source[end:]
    old=' ldd r19,Z+46\n';assert source.count(old)==1
    source=source.replace(old,' movw r30,r14\n ldd r19,Z+10\n')
    source='/* Generated from the v91 callback: same bounded FG input; phase1\n * streams straight into the checked ASM Push. Stream capacity is offset10.\n */\n'+source
    init=(ROOT/'src/NativeFightPlan.c').read_text().split('\nstatic u8 flush(',1)[0]
    table=','.join(str(layout(n)) for n in range(10,251,10))
    return {'NativeFightStreamVisit.s':source,'NativeFightStreamInit.c':
        '/* Generated checked initializer only; no Stage or Consume linked. */\n'+init+'\n',
        'NativeFightStreamLayouts.inc':'/* Generated stream batch partitions. */\n'+table+'\n'}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    for name,source in generate().items():
        path=ROOT/'src'/name
        if args.check:assert path.read_text()==source,path
        else:path.write_text(source)


if __name__=='__main__':main()
