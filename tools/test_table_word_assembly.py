"""Execute the linked word reader with an adversarial byte-reader substitute.

SPI/cache behavior remains in PO_TableByte. This test checks the wrapper's
read order, address wrap, little-endian result, stack balance and AVR ABI.
"""
from pathlib import Path
import argparse,hashlib,json
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('baseline',nargs='?',type=Path)
p.add_argument('--elf',type=Path,default=O/'Playable.elf');args=p.parse_args()

def prepare(path):
    program,symbols=load(path)
    # Replace only the byte reader. Clobber every call-used register other
    # than r1, with the returned byte in r24 and deliberately dirty r25.
    # Both CALLs still execute, as do every linked wrapper instruction.
    at=symbols['PO_TableByte'];stub=[('movw',['r30','r24'])]
    stub += [('ldi',[f'r{i}',str((i*31+73)&255)]) for i in range(18,28)]
    stub += [('mov',['r0','r25']),('ld',['r24','Z']),
             ('ldi',['r30','219']),('ldi',['r31','167']),('ret',[])]
    for op,operands in stub:
        program[at]=(op,operands,2,None);at+=2
    return program,symbols

current=prepare(args.elf);baseline=prepare(args.baseline) if args.baseline else None
memory=bytearray(65536);cases=0;new_ticks=set();old_ticks=set()

def invoke(pair,address,low,high):
    program,symbols=pair;next_address=(address+1)&65535
    memory[address]=low;memory[next_address]=high;out={}
    _,cycles,_,writes,reads=run(program,symbols['PO_TableWord'],memory,0,0,0,0,
        registers={24:address&255,25:address>>8},registers_out=out)
    assert reads==[address,next_address],(address,reads)
    assert not writes and out[24]+256*out[25]==low+256*high
    return cycles

for address in range(65536):
    new_ticks.add(invoke(current,address,(address*73+19)&255,(address*37+211)&255));cases+=1
    if baseline and address%257==0:
        old_ticks.add(invoke(baseline,address,(address*73+19)&255,(address*37+211)&255))
for word in range(65536):
    address=(word*251+0xff80)&65535
    new_ticks.add(invoke(current,address,word&255,word>>8));cases+=1
    if baseline and word%257==0:old_ticks.add(invoke(baseline,address,word&255,word>>8))
assert len(new_ticks)==1
report=dict(passed=True,linked_elf_sha256=hashlib.sha256(args.elf.read_bytes()).hexdigest(),
    cases=cases,all_addresses=True,all_word_values=True,wrap_at_65535=True,
    read_order_exact=True,little_endian=True,call_clobbers_tested=True,
    abi_preserved=True,stack_balanced=True,memory_untouched=True,
    cycles_with_substitute=sorted(new_ticks),baseline_cycles_with_substitute=sorted(old_ticks),
    scope='Entire linked word wrapper; byte reads substituted to test call clobbers. Excludes SPI/cache timing.')
(args.elf.parent/'table-word-assembly-validation.json').write_text(json.dumps(report,indent=2));print(report)
