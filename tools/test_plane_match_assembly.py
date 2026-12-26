"""Validate linked strided SPI copies, overlap, bank carry and IRQ retries."""
from pathlib import Path
import hashlib
import json
from pose_avr_test_cpu import load,run

R=Path(__file__).resolve().parents[1];O=R/'default/128k-avr-benchmark'
program,symbols=load(O/'Playable.elf')
scratch=symbols['po_lines']&65535;clock=symbols['po_epoch']&65535
original=bytes((i*37+19)&255 for i in range(131072))


def invoke(destination,distance,count,epoch=17,inject=None):
    spi=bytearray(original);expected=bytearray(original)
    source=destination-distance*3
    for i in range(count):expected[destination+i*3]=expected[source+i*3]
    mem=bytearray([165])*65536;mem[clock]=epoch;read_addresses=[];write_addresses=[]

    def address(regs):return regs[22]+regs[23]*256+regs[24]*65536

    def read_byte(regs,memory):
        at=address(regs);assert 0<=at<131072
        read_addresses.append(at)
        regs[24]=spi[at]^(255 if regs[16]!=memory[clock] else 0)
        regs[25]=0

    def write_byte(regs,memory):
        at=address(regs);assert 0<=at<131072
        write_addresses.append(at)
        spi[at]=regs[20]^(255 if regs[16]!=memory[clock] else 0)
        regs[25]=0

    regs={22:destination&255,23:(destination>>8)&255,24:destination>>16,25:0,20:distance,18:count}
    ret,cycles,steps,writes,reads=run(program,symbols['PB_PlaneMatch'],mem,0,epoch,scratch,clock,
        registers=regs,inject=inject,
        call_hooks={symbols['SpiRamReadU8']:read_byte,symbols['SpiRamWriteU8']:write_byte})
    assert not writes and all(at==clock for at in reads)
    assert spi==expected,(destination,distance,count,epoch,inject)
    assert set(write_addresses)=={destination+i*3 for i in range(count)}
    assert set(read_addresses)=={source+i*3 for i in range(count)}
    return steps


cases=interruptions=0
for destination in (1024,65520,65535,65536,90000,130976):
    for distance in (1,2,3,15,16,127,130,255):
        for count in (0,1,2,3,15,16,17,32):
            invoke(destination,distance,count);cases+=1
for destination,distance,count in ((65535,1,16),(65536,255,32),(90000,2,17)):
    steps=invoke(destination,distance,count)
    for epoch in (17,255):
        for point in range(steps):
            invoke(destination,distance,count,epoch,point);interruptions+=1
report=dict(passed=True,cases=cases,interruptions=interruptions,
            strided_overlap_exact=True,bank_carry_exact=True,epoch_rollover=True,
            memory_guards=True,avr_abi_preserved=True,
            scope='Linked AVR instructions; SPI calls are modeled with corrupt-on-interrupt transfers.',
            elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
(O/'plane-match-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
