#!/usr/bin/env python3
"""Execute complete C/ASM packed sequences, with actual ROM command oracle.

Synthetic command streams live in retained RAM $500..$5ff, not a mock reader.
Original stream/status cases use the actual allocated128KiB SPI image. Invalid
port API/commands and deliberately dropped RAM reads compare against C only.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

from mini6502 import CPU
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI

ROOT=Path(__file__).resolve().parents[1]
RAM,SIZE,PHYSICAL=0x500,0x800,816


def packed(value):
    return value[:256]+value[0x300:0x400]+value[0x4d0:0x600]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--fuzz-cases',type=int,default=4096)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}

    def bind(path,expected=None):
        path=Path(path).resolve()
        raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or digest==expected,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest
        return raw

    prepared=json.loads(bind(args.prepared/'validation.json'))
    assert prepared['passed'] and prepared['complete_assembly_Mac_sequence']
    for path,digest in prepared['source_bindings'].items():bind(path,digest)
    bind(args.prepared/'movement.elf')
    program,symbols=load(args.prepared/'movement.elf')
    flash=bind(args.prepared/'movement.bin').ljust(65536,b'\0')
    prg=bind(ROOT/'assets/punchout.nes')[16:131088]
    base=bytearray(65536)
    base[0x8000:0xa000]=prg[11*8192:12*8192]
    base[0xa000:]=prg[13*8192:]
    images=[bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin') for match in range(14)]
    trace=prepared['dispatch_trace'];ignored={0x62}|({0xee,0xef} if not trace else set())
    rng=random.Random(0x4698501);regs_rng=random.Random(0x4698502)
    data_start,data_end,bss_end=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
    targets=[]
    stats={entry:dict(calls=0,total_clocks=0,maximum_clocks=0,maximum_stack_bytes=0)
           for entry in ('PO_MacSequence_Frame','PO_NativePackedMacSequence_Frame')}
    injected=0

    def call(target,entry,size=SIZE,arm=False):
        nonlocal injected
        memory=target['memory'];bus=target['bus'];origin=target['clock'];armed=arm
        registers={r:regs_rng.randrange(256) for r in (*range(2,18),28,29)}
        registers.update({24:RAM&255,25:RAM>>8,22:size&255,23:size>>8})
        final={}

        def receive(address,clock):
            nonlocal armed,injected
            value=bus.read(address,origin+clock)
            if address==0x4e and armed:
                armed=False;at=symbols['po_epoch']&65535
                memory[at]=(memory[at]+1)&255;injected+=1
                return value^128
            return value

        _,clocks,_,writes,reads=run(program,symbols[entry],memory,0,0,0,0,
            registers=registers,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000000,
            io_read=receive,io_write=lambda address,value,clock:bus.write(address,value,origin+clock))
        target['clock']+=clocks+32
        assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29)),(entry,'ABI')
        assert memory[0x5d:0x5f]==(4351).to_bytes(2,'little')
        allowed=set(range(RAM,RAM+PHYSICAL))|set(range(data_start,bss_end))|set(range(0xe00,4352))|set(range(0x20,0x60))
        assert set(reads)<=allowed and set(writes)<=allowed,(entry,'bounds')
        assert memory[RAM-16:RAM]==b'\xa5'*16 and memory[RAM+PHYSICAL:RAM+PHYSICAL+16]==b'\xa5'*16
        assert bus.port&16 and bus.pending is None and not bus.stores
        assert not memory[symbols['po_error']&65535]
        if entry in stats:
            metric=stats[entry];metric['calls']+=1;metric['total_clocks']+=clocks
            metric['maximum_clocks']=max(metric['maximum_clocks'],clocks)
            stack=[at for at in writes if at>=0xe00]
            metric['maximum_stack_bytes']=max(metric['maximum_stack_bytes'],4352-min(stack) if stack else 0)
        return final[24]

    def prepare(match):
        nonlocal targets
        for target in targets:assert bytes(target['bus'].image)==images[target['match']]
        targets=[]
        for _ in range(2):
            memory=bytearray(65536);memory[0x22]=0xb5;memory[0x5d:0x5f]=(4351).to_bytes(2,'little')
            memory[RAM-16:RAM+PHYSICAL+16]=b'\xa5'*(PHYSICAL+32)
            if data_end>data_start:
                start=symbols['__data_load_start'];memory[data_start:data_end]=flash[start:start+data_end-data_start]
            memory[symbols['po_opponent']&65535]=match
            target=dict(memory=memory,bus=CacheSPI(bytearray(images[match]),memory),clock=0,match=match)
            call(target,'PO_TableReset',arm=True)
            targets.append(target)

    cases=rom_cases=0;kinds=Counter();errors=Counter();handlers=set();stream_digest=hashlib.sha256()
    ROM_unretained_reads=Counter()

    def check(state,kind,size=SIZE,rom=True):
        nonlocal cases,rom_cases
        results=[]
        for target,entry in zip(targets,stats):
            memory=target['memory'];memory[RAM-16:RAM+PHYSICAL+16]=b'\xa5'*(PHYSICAL+32)
            memory[RAM:RAM+PHYSICAL]=packed(state)
            status=call(target,entry,size)
            actual=bytearray(memory[RAM:RAM+PHYSICAL])
            results.append((status,bytes(actual)))
        if results[0]!=results[1]:
            differences=[i for i,(a,b) in enumerate(zip(results[0][1],results[1][1])) if a!=b]
            failure=dict(case=cases,kind=kind,size=size,C=results[0][0],ASM=results[1][0],
                         differences=[dict(packed_address=i,C=results[0][1][i],ASM=results[1][1][i]) for i in differences[:32]])
            (args.output/'failure.json').write_text(json.dumps(failure,indent=2)+'\n')
            (args.output/'failure-input.bin').write_bytes(state)
            raise AssertionError(failure)
        status,actual=results[1]
        if rom and status==0 and size==SIZE:
            memory=bytearray(base);memory[:SIZE]=state
            cpu=CPU(memory);cpu.pc=0x8319;cpu.depth=1;cpu.push(0x6f);cpu.push(0xff)
            represented=True
            for step in range(100000):
                if cpu.pc==0x7000:break
                # Validate the packed-input domain BEFORE comparing results.
                # Synthetic pointer-changing commands may address RAM omitted
                # by the packed layout. They still compare C/ASM, but cannot
                # establish ROM parity for memory the port does not retain.
                if memory[cpu.pc]==0xb1 and memory[(cpu.pc+1)&65535] in (0x54,0xe0):
                    zp=memory[(cpu.pc+1)&65535]
                    address=((memory[zp]|memory[(zp+1)&255]<<8)+cpu.y)&65535
                    if address<SIZE and not (address<256 or 0x300<=address<0x400 or 0x4d0<=address<0x600):
                        ROM_unretained_reads[address]+=1;represented=False;break
                handlers.add(cpu.pc)
                assert cpu.step(),('ROM return',kind)
            else:raise AssertionError(('ROM loop',kind,hex(cpu.pc)))
            if represented:
                want=bytearray(packed(memory[:SIZE]))
                for address in ignored:want[address]=0
                comparable=bytearray(actual)
                for address in ignored:comparable[address]=0
                if comparable!=want:
                    differences=[i for i,(a,b) in enumerate(zip(comparable,want)) if a!=b]
                    failure=dict(case=cases,kind=kind,ROM_differences=[dict(packed_address=i,ASM=actual[i],ROM=want[i]) for i in differences[:32]])
                    (args.output/'failure.json').write_text(json.dumps(failure,indent=2)+'\n')
                    (args.output/'failure-input.bin').write_bytes(state)
                    raise AssertionError(failure)
                rom_cases+=1
        cases+=1;kinds[kind]+=1;errors[status]+=1
        stream_digest.update(size.to_bytes(2,'little')+state+bytes((status,))+actual)
        if cases%4096==0:print('PASS complete packed sequence',cases,'cases',rom_cases,'ROM',flush=True)
        return status

    def state():
        value=bytearray(rng.randbytes(SIZE))
        value[0x50]=value[0x52]=1;value[0x53]=0;value[0x54:0x56]=b'\x00\x05'
        value[0x7d:0x80]=b'\x00\x80\x05'
        value[0x500:0x600]=bytes((0x80,1))*128
        return value

    def command(code,operands,kind='all-command-bytes',changes=None,offset=0):
        value=state();value[0x53]=offset
        stream=bytes((code,*operands,0x80,1))
        for index,byte in enumerate(stream):value[0x500+((offset+index)&255)]=byte
        for address,byte in (changes or {}).items():value[address]=byte
        return check(value,kind)

    prepare(0)
    secondary={0:[0x20],1:[0x20],2:[0x20],3:[0x10,0x55,0x20],4:[0x20],5:[0x21],
               6:[1],7:[0x21],8:[0x21],9:[0x80,5],10:[],11:[],12:[0x94],13:[0x10,0,0x55,0x20]}
    special={0:[0x20,0x22],1:[0x80,5,0],2:[],3:[0x20],4:[],5:[4],6:[0x35,0],7:[0x22,0x44,0],
             8:[0x10],10:[0x10,0x42,0],11:[],12:[],13:[0x42],15:[]}
    for code in range(256):
        high,low=code>>4,code&15
        operands=({0:[0x23],1:[0x23,0x35],2:[3],3:[0x20],4:[0x23,3]}.get(high,[2]) if high<9
                  else special.get(low,[]) if high==15 else secondary.get(low,[]))
        for _ in range(8):command(code,operands)
    for group in range(9,15):
        for value in range(256):command(group*16+12,[value],'all-sound-bytes')
    for threshold in range(16):
        for value in range(256):command(0x30|threshold,[0x20],'all-RNG-thresholds',{0x18:value})
    for gate in (0,1,0x80):
        for history in (0,1,0x80,0x81,255):
            for direction in range(16):
                command(0x94,[0x20],'guard-history',{0x6a:gate,0xd3:history,0xd2:direction})
    for value in (0,1,2,3,0x7f,0x80,0x81,255):
        for index in (0,253,254,255):
            changes={0x58:value}
            if index==253 and 3<=value<128:changes.update({0x500:0x80,0x501:5,0x502:0})
            command(0xf0,[0x20,0x22],'contact-wait-and-wrap',changes,index)
    for opcode in (0xf8,0xfa):
        for address in range(256):
            operands=[address] if opcode==0xf8 else [address,0x42,0]
            command(opcode,operands,'all-zero-page-writes')
    for code,operands,changes in ((0x11,[0x23,0],{}),(0x21,[0],{0x15:0}),
        (0x30,[0x20],{}),(0x90,[0x20],{0xd3:0}),(0x93,[0x10,0x55,0x20],{}),
        (0xf3,[0x20],{0x56:1}),(0xf0,[0x20,0x22],{0x58:3})):
        for offset in range(248,256):command(code,operands,'index-zero-fallthroughs',changes,offset)
    for timer in range(256):
        value=state();value[0x52]=timer;check(value,'countdown')
        value[0x50]=0;check(value,'inactive')
    for index in range(args.fuzz_cases):
        code=rng.randrange(256);high,low=code>>4,code&15
        operands=({0:[rng.randrange(98)],1:[rng.randrange(98),rng.randrange(256)],
            2:[rng.randrange(256)],3:[rng.randrange(32,64)],4:[rng.randrange(98),rng.randrange(256)]}.get(high,[rng.randrange(256)])
            if high<9 else special.get(low,[]) if high==15 else secondary.get(low,[]))
        command(code,operands,'seeded-command-fuzz',offset=rng.randrange(240))
    for stream in (bytes((0xf1,0,5,0)),bytes((0x3f,0)),
                   bytes((0xf8,0x4a,0xf1,0,5,0)),bytes((0xfa,0x10,0x42,0,0xf1,0,5,0))):
        value=state();value[0x500:0x500+len(stream)]=stream
        assert check(value,'command-budget-limits',rom=False)==3
    # Real status initialization across every actual allocated image. Include
    # invalid start states as exact C API comparisons, without a ROM claim.
    for match in range(14):
        prepare(match)
        for code in range(128,256):
            value=state();value[0x50]=code;value[0xbc]=1
            check(value,'all-start-statuses-all-images')
    prepare(0)
    for size in (0,1,0x4c9,0x4ca,0x7ff,0x800,0x9800,0x9801,0xa000,0xffff):
        for status in (0,1,0x81,0x8f):
            value=state();value[0x50]=status
            check(value,'logical-size-boundaries',size=size,rom=False)
    for address in (0xff,0x100,0x2ff,0x300,0x3ff,0x400,0x410,0x4cf,0x4d0,0x5ff,
                    0x600,0x7ff,0x800,0x97ff,0x9800,0x9fff,0xa000,0xffff):
        value=state();value[0x54:0x56]=address.to_bytes(2,'little');value[0x53]=0
        check(value,'READ-address-domains',rom=False)
    for target in targets:assert bytes(target['bus'].image)==images[target['match']]
    for path in (Path(__file__),ROOT/'tools/mini6502.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):
        bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    required=set()
    for address,count in ((0x8338,16),(0x83b2,14),(0x84f0,16)):
        required.update(int.from_bytes(base[address+2*i:address+2*i+2],'little') for i in range(count))
    required.discard(0)
    assert required<=handlers,('unvisited original command handlers',sorted(required-handlers))
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=prepared['compiler'],dispatch_trace=trace,seed=0x4698501,cases=cases,
        executed_ROM_cases=rom_cases,C_only_cases=cases-rom_cases,cases_by_kind=dict(kinds),
        error_results=dict(errors),original_command_handlers_verified=len(required),
        synthetic_unretained_ROM_read_cases=sum(ROM_unretained_reads.values()),
        synthetic_unretained_ROM_reads={hex(address):count for address,count in ROM_unretained_reads.items()},
        ABI_packed_bounds_stack_SPI_guards=True,unchanged_SPI_images=True,
        full_physical_C_ASM_RAM_match=True,
        all_original_command_handlers_executed=True,epoch_corruptions_retried=injected,
        statistics=stats,case_result_sha256=stream_digest.hexdigest(),
        full_movement_mechanics_verified=False,field469_verified=False,whole_bout_pacing_verified=False,
        source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS complete packed Mac sequence',cases,'cases;',rom_cases,'executed ROM;',len(required),'handlers',flush=True)
    print(json.dumps(stats,indent=2))


if __name__=='__main__':main()
