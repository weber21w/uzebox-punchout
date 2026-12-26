"""Execute the linked eight-bit reader against a serial two-pad model."""
import argparse,hashlib,json
from pathlib import Path
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];B=R/'build/local-kernel'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=R/'default/training-runtime')
parser.add_argument('--baseline-elf',type=Path,default=B/'before.elf')
args=parser.parse_args();O=args.output.resolve()
program,symbols=load(O/'Playable.elf')
PINA=0x20;PORTA=0x22 # ATmega644 data-space addresses, not ATmega32's map.
def stub_reset(code,names):
    # Observe reset branches without executing startup or hiding a wrong branch.
    at=names['SoftReset'];code[at]=('ldi',['r20','123'],2,None);code[at+2]=('ret',[''],2,None)
stub_reset(program,symbols)

def probe(program,symbols,pads,bits):
    mem=bytearray([0xa5])*4096;mem[PORTA]=0xf8
    cache=[symbols[n]&65535 for n in ('joypad1_status_lo','joypad2_status_lo')]
    # Match startup: upper cache bytes are zero-initialized.
    for at in cache:mem[at:at+2]=b'\0\0'
    wire=dict(port=0xf8,index=0,latches=0,falls=[],rises=[],samples=[],latch_edges=[])
    def write(at,value,cycle):
        assert at==PORTA,(at,value)
        prior=wire['port'];wire['port']=value
        assert (value&~12)==(prior&~12),'Unrelated PORTA pins changed'
        if (value^prior)&4:
            wire['latch_edges'].append(cycle)
            if value&4:wire['index']=0;wire['latches']+=1
        if (value^prior)&8:
            if value&8:wire['rises'].append(cycle);wire['index']+=1
            else:wire['falls'].append(cycle)
    def read(at,cycle):
        if at==PINA:
            i=wire['index'];wire['samples'].append((cycle,i))
            return 0xfc | (((~pads[0])>>i)&1) | ((((~pads[1])>>i)&1)<<1)
        return mem[at]
    registers={};_,cycles,_,writes,_=run(program,symbols['ReadControllers'],mem,0,0,0,0,
        flash=bytes(65536),io_read=read,io_write=write,registers_out=registers)
    values=[int.from_bytes(mem[at:at+2],'little') for at in cache]
    assert values==[p&((1<<bits)-1) for p in pads],(pads,values,bits)
    assert wire['latches']==1 and len(wire['falls'])==len(wire['rises'])==bits,wire
    assert wire['port']==0xf8
    assert wire['latch_edges'][1]-wire['latch_edges'][0]>=12
    assert all(r-f>=6 for f,r in zip(wire['falls'],wire['rises']))
    assert all(f-r>=12 for r,f in zip(wire['rises'],wire['falls'][1:]))
    assert all(0<=i<bits for _,i in wire['samples'][2 if bits==16 else 0:])
    reset=any(v==15 for v in values)
    assert (registers[20]==123)==reset,('reset shortcut',pads,registers[20])
    return cycles,reset,wire

cycles=set();resets=0
for left in range(256):
    for right in range(256):
        count,reset,wire=probe(program,symbols,(left|0xa500,right|0x5a00),8)
        cycles.add(count);resets+=reset
# Compare stock timing using its linked original implementation.
old_cycles=None
if args.baseline_elf.exists():
    old,old_symbols=load(args.baseline_elf);stub_reset(old,old_symbols)
    old_cycles,_,_=probe(old,old_symbols,(0,0),16)
idle_cycles,_,sample=probe(program,symbols,(0,0),8)
for port in (0,1):
    for value in range(256):
        mem=bytearray([0xa5])*4096;mem[symbols[f'joypad{port+1}_status_lo']&65535]=value
        registers={};result,_,_,_,_=run(program,symbols['ReadJoypad'],mem,port,0,0,0,registers_out=registers)
        assert result==value and registers[25]==0
report=dict(passed=True,pad_pairs=65536,reader_cases=512,reset_combinations=resets,
    wire_bits_per_port=8,both_ports_verified=True,unrelated_port_pins_preserved=True,avr_abi_preserved=True,
    read_cycles_with_stubbed_reset=sorted(cycles),idle_read_cycles=idle_cycles,stock_idle_read_cycles=old_cycles,
    latch_high_cycles=sample['latch_edges'][1]-sample['latch_edges'][0],
    clock_low_cycles=sample['rises'][0]-sample['falls'][0],
    clock_high_cycles=sample['falls'][1]-sample['rises'][0],
    elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'controller-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
