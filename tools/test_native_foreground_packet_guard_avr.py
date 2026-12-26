#!/usr/bin/env python3
"""Execute resident PT52 guards against an independent segment/overlap oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]


def oracle(raw,target,length,match):
    size=int.from_bytes(raw[4:6],'little');count=raw[6]
    if raw[:4]!=b'PT52' or size<15 or not 1<=count<=5 or raw[7]!=match:return False
    end=0
    for i in range(count):
        p=raw[8+7*i:15+7*i]
        begin=int.from_bytes(p[:2],'little');at=int.from_bytes(p[2:5],'little');n=int.from_bytes(p[5:7],'little')
        if begin!=(end-21 if i else 0) or (i and end<21) or not n or (count>1 and n<22):return False
        if begin>=size or n>size-begin:return False
        if at>=131072 or at+n>131072 or at%65536+n>65536:return False
        if target<at+n and at<target+length:return False
        end=begin+n
    return end==size


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or digest==expected,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    built=json.loads(bind(args.prepared/'validation.json'));assert built['passed']
    for path,digest in built['source_bindings'].items():bind(path,digest)
    program,symbols=load(args.prepared/'rows.elf');bind(args.prepared/'rows.elf')
    flash=bind(args.prepared/'rows.bin').ljust(65536,b'\0');assert 'packet_safe' in symbols
    rng=random.Random(0x4698901);cases=[];digest=hashlib.sha256();accepted=0;maxstack=0
    def add(raw,target=120000,length=448,match=2,kind='synthetic'):
        assert len(raw)==43;cases.append((bytes(raw),target,length,match,kind))
    def packet(count,n=80,match=2):
        raw=bytearray(43);raw[:4]=b'PT52';raw[6]=count;raw[7]=match;end=0
        for i in range(count):
            begin=end-21 if i else 0
            struct.pack_into('<H',raw,8+7*i,begin)
            raw[10+7*i:13+7*i]=(4096+i*20480).to_bytes(3,'little')
            struct.pack_into('<H',raw,13+7*i,n);end=begin+n
        struct.pack_into('<H',raw,4,end);return raw
    for match in range(14):
        image=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin')
        layout=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.json'))
        raw=image[31232+437:31232+480]
        for target,length in ((layout['fixed_addresses']['pose_cache'],448),(layout['native_foreground_cache']['tail_address'],49)):
            assert oracle(raw,target,length,match);add(raw,target,length,match,'resident')
    for count in range(1,6):
        for n in (22,23,80,1000):
            raw=packet(count,n);add(raw,kind='legal-count')
            for i in range(count):
                at=int.from_bytes(raw[10+7*i:13+7*i],'little')
                for target in (at-49,at-48,at,at+n-1,at+n):add(raw,target,49,kind='every-segment-overlap')
    base=packet(2)
    for byte in range(8):
        for value in range(256):
            raw=bytearray(base);raw[byte]=value;add(raw,kind='all-header-bytes')
    for at in (0,65520,65521,65522,65535,65536,131056,131057,131058,131071,131072,16777215):
        raw=packet(1,15);raw[10:13]=at.to_bytes(3,'little');add(raw,0 if at>=65536 else 130000,49,kind='bank-boundaries')
    for _ in range(4096):
        raw=packet(rng.randrange(1,6),rng.randrange(22,1001),rng.randrange(14));match=raw[7]
        target=rng.randrange(131072-448);length=rng.choice((49,448))
        if rng.randrange(4)==0:
            i=rng.randrange(raw[6]);target=int.from_bytes(raw[10+7*i:13+7*i],'little')+rng.randrange(22)
        if rng.randrange(2):raw[rng.randrange(43)]=rng.randrange(256)
        add(raw,target,length,match,'seeded-fuzz')
    kinds={}
    for raw,target,length,match,kind in cases:
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        state,source=0x640,0x680;mem[state-1:state+23]=b'\xa5'*24;mem[state+19]=match
        error=rng.randrange(256);mem[state+21]=error
        mem[source-1:source+44]=b'\xa5'+raw+b'\xa5'
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)}
        saved.update({24:state&255,25:state>>8,22:source&255,23:source>>8,
            18:target&255,19:(target>>8)&255,20:(target>>16)&255,21:(target>>24)&255,
            16:length&255,17:length>>8});final={}
        _,clocks,_,writes,reads=run(program,symbols['packet_safe'],mem,0,0,0,0,
            registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=100000)
        want=oracle(raw,target,length,match)
        assert final[24]==want and mem[state+21]==(error if want else 1),(kind,raw.hex(),target,length,want,final[24])
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29))
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        assert mem[source:source+43]==raw and mem[source-1]==mem[source+43]==mem[state-1]==mem[state+22]==165
        allowed=set(range(0x20,0x60))|set(range(state,state+22))|set(range(source,source+43))|set(range(0xf00,4352))
        assert set(reads)<=allowed and set(writes)<=allowed
        stack=[at for at in writes if at>=0xf00];maxstack=max(maxstack,4352-min(stack) if stack else 0)
        digest.update(raw+struct.pack('<IHB',target,length,match)+bytes((want,mem[state+21])))
        accepted+=want;kinds[kind]=kinds.get(kind,0)+1
    for path in (Path(__file__),ROOT/'src/NativeForegroundPacketGuard.inc',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,sha in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha,path
    result=dict(passed=True,component_only=True,ship_eligible=False,cases=len(cases),accepted=accepted,rejected=len(cases)-accepted,
        cases_by_kind=kinds,seed=0x4698901,all_five_segment_counts_executed=True,all_physical_segments_checked_for_overlap=True,
        independent_header_range_overlap_oracle=True,ABI_input_and_stack_guards=True,maximum_stack_bytes=maxstack,
        result_sha256=digest.hexdigest(),source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS PT52 guard',len(cases),'accepted',accepted,'stack',maxstack,flush=True)


if __name__=='__main__':main()
