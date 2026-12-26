"""Check every decoded-cache ownership bit using the linked AVR instructions."""
from pathlib import Path
import hashlib
import json
from pose_avr_test_cpu import load, run

R=Path(__file__).resolve().parents[1]
O=R/'default/128k-avr-benchmark'
program,symbols=load(O/'Playable.elf')
flash=(O/'Playable.bin').read_bytes()
active=symbols['pb_active_pins']&65535
pending=symbols['pb_build_pins']&65535
scratch=symbols['po_lines']&65535
clock=symbols['po_epoch']&65535


def invoke(slot,operation,pattern,inject=None,membership=None):
    mem=bytearray([165])*65536
    mem[active:active+12]=bytes((pattern+i*37)&255 for i in range(12))
    mem[pending:pending+12]=bytes((255-pattern-i*71)&255 for i in range(12))
    if membership is not None:
        for base,bit in ((active,1),(pending,2)):
            at=base+slot//8
            mem[at]=(mem[at]&~(1<<(slot&7)))|((1<<(slot&7)) if membership&bit else 0)
    before=mem[:]
    expected=(mem[active+slot//8]|mem[pending+slot//8])&(1<<(slot&7))
    ret,cycles,steps,writes,reads=run(program,symbols[operation],mem,0,17,scratch,clock,
        registers={24:slot},inject=inject,flash=flash)
    if operation=='pb_pin':
        before[pending+slot//8]|=1<<(slot&7)
        assert writes==[pending+slot//8]
    else:
        assert ret==expected and not writes
    if inject is not None:
        before[clock]=18
        before[scratch:scratch+448]=bytes([40])*448
    assert mem==before,(slot,operation,pattern,inject)
    assert all(active<=a<active+12 or pending<=a<pending+12 for a in reads)
    return steps,cycles


cases=interruptions=0
for slot in range(96):
    for operation in ('pb_pin','pb_pinned'):
        for pattern in (0,1,85,127,128,170,254,255):
            invoke(slot,operation,pattern);cases+=1
        for membership in range(4):
            invoke(slot,operation,85,membership=membership);cases+=1
        steps,_=invoke(slot,operation,85)
        for point in range(steps):
            invoke(slot,operation,85,point);interruptions+=1
report=dict(passed=True,cases=cases,interruptions=interruptions,
            all_96_slots=True,memory_guards=True,avr_abi_preserved=True,
            elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
(O/'pin-assembly-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
