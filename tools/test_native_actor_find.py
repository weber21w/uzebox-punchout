#!/usr/bin/env python3
"""Execute C/ASM actor priority admission and actual metadata fallback.

An independent rectangle/header oracle checks virtual overlay decisions.
Every result, sticky error, input/output alias and real SPI image is compared
to the old C implementation; unknown/mixed domains retain its exact result.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]
STATE,CACHE,KEY,FG,OUT=0x640,0x800,0x680,0x900,0xb00


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('reference','prepared','output'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--fuzz-per-match',type=int,default=512)
    a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    rng=random.Random(0x4698201)

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert expected is None or actual==expected,path
        assert bindings.get(str(path),actual)==actual,path
        bindings[str(path)]=actual;return raw

    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for path,h in v['source_bindings'].items():bind(path,h)
        return v

    mac={(c['class_id'],c['fine']):c for c in json.loads(bind(ROOT/'build/native-solo-mac-font-v71/choices.json'))}
    refs={(c['class_id'],c['fine']):c for c in json.loads(bind(ROOT/'build/native-referee-font-v76/choices.json'))}
    sources={};images={}
    for match in range(14):
        path=ROOT/'build/native-referee-ready-allocated-v75'
        images[match]=bind(path/f'fight-{match:02}.bin')
        layout=json.loads(bind(path/f'fight-{match:02}.json'))
        sources[match]={(r['class_id'],r['fine']):r for r in layout['referee_sources']['rows']}

    def overlay(key,fg,length,match,classes,error):
        if error or not fg or not 2<=length<=307 or (length-2)%5 or len(fg)<length or fg[0]!=match:return None
        m,r,fine,mo,ro=struct.unpack('<HH3B',key)
        if fine>7:return None
        clip=0
        if not m and not mo and r<=classes and match<14 and (ro<=7 or 16<=ro<=32) and (r,fine) in refs:
            choice=refs[r,fine];source=sources[match].get((r,fine))
            relative=source['x'] if source else choice['x'];span=64 if source else choice['span']
            left=ro*8+relative+184-fg[1];right=left+span
            if not 0<=left<=224:return None
            if source:
                if length!=2 or not 16<=left<=143:return None
            elif right>224:clip=225-left;right=224
            tag=0xc000|(r<<3)|fine;crop=8;zero_span_exempt=True
        elif m and m<=classes and not r and not ro and 9<=mo<=16 and (m,fine) in mac:
            choice=mac[m,fine];left=((mo*8)&255)+176-fg[1];right=left+choice['width']
            if left<-8 or right>216:return None
            tag=0x8000|(m<<3)|fine;crop=16;zero_span_exempt=False
        else:return None
        for at in range(2,length,5):
            bank,tile,phase,attr,x=fg[at:at+5]
            if bank>31 or phase>7 or attr&28 or not 8<x<240:return None
            x-=crop
            if not attr&32 and (not zero_span_exempt or right>left) and x<right and x+8>left:return None
        return struct.pack('<HB4x',tag,clip)

    class Target:
        def __init__(self,path,entry):
            self.report=report(path/'validation.json');self.entry=entry
            bind(path/'rows.elf');self.program,self.symbols=load(path/'rows.elf')
            self.flash=bind(path/'rows.bin').ljust(65536,b'\0');self.stack=self.maximum=self.calls=0

        def put(self,name,value):self.mem[self.symbols[name]&65535]=value

        def call(self,name,args,to=OUT):
            registers={r:rng.randrange(256) for r in (*range(2,18),28,29)};registers.update(args);final={}
            _,clocks,_,writes,_=run(self.program,self.symbols[name],self.mem,0,0,0,0,
                registers=registers,registers_out=final,flash=self.flash,hardware_stack=True,
                io_read=self.bus.read,io_write=self.bus.write,max_steps=1000000)
            assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29))
            assert self.mem[0x5d]|self.mem[0x5e]<<8==4351
            assert self.bus.port&16 and self.bus.pending is None and not self.bus.stores
            low,high=(self.symbols[n]&65535 for n in ('__data_start','__bss_end'))
            allowed=set(range(0x20,0x60))|set(range(low,high))|set(range(0xf00,4352))
            allowed|=set(range(STATE,STATE+28))|set(range(CACHE,CACHE+16))|set(range(to,to+7))
            assert set(writes)<=allowed,(name,set(writes)-allowed)
            stack=[at for at in writes if at>=0xf00];self.stack=max(self.stack,4352-min(stack) if stack else 0)
            self.maximum=max(self.maximum,clocks);self.calls+=1
            return bool(final[24])

        def prepare(self,image,match):
            self.mem=bytearray(65536);self.mem[0x5d:0x5f]=(4351).to_bytes(2,'little');self.mem[0x22]=0xb5
            low,high=(self.symbols[n]&65535 for n in ('__data_start','__data_end'))
            if high>low:self.mem[low:high]=self.flash[self.symbols['__data_load_start']:self.symbols['__data_load_end']]
            self.put('po_epoch',77);self.put('po_opponent',match);self.put('po_native_prepare_open',1)
            self.mem[STATE-1:STATE+29]=b'\xa5'*30;self.mem[CACHE-1:CACHE+17]=b'\xa5'*18
            self.bus=CacheSPI(bytearray(image),self.mem);self.image=image
            self.call('PO_TableReset',{})
            assert self.call('PO_NativeDirectMetadata_Init',{24:STATE&255,25:STATE>>8,22:CACHE&255,23:CACHE>>8})
            self.context=bytes(self.mem[STATE:STATE+28]);self.cache=bytes(self.mem[CACHE:CACHE+16])

    targets=[Target(a.reference,'PO_NativeReferee_Find'),Target(a.prepared,'PO_NativeActor_Find')]
    cases=selected=physical=rejected=virtual_mac=virtual_ref=0;kinds={};front_cases=behind_cases=alias_cases=0

    def check(key,fg,kind,match,length=None,changes=(),to=OUT,null=None):
        nonlocal cases,selected,physical,rejected,virtual_mac,virtual_ref
        if length is None:length=len(fg)
        results=[];oracle=None
        for t in targets:
            t.mem[STATE:STATE+28]=t.context;t.mem[CACHE:CACHE+16]=t.cache
            t.mem[KEY-8:KEY+16]=b'\xa5'*24;t.mem[FG-8:FG+316]=b'\xa5'*324;t.mem[OUT-8:OUT+16]=b'\xa5'*24
            t.mem[KEY:KEY+7]=key;t.mem[FG:FG+len(fg)]=fg
            for offset,value in changes:t.mem[STATE+offset]=value
            state_match=t.mem[STATE+23];classes=int.from_bytes(t.mem[STATE+14:STATE+16],'little');error=t.mem[STATE+27]
            before=bytes(t.mem[to:to+7]);key_before=bytes(t.mem[KEY-8:KEY+16]);fg_before=bytes(t.mem[FG-8:FG+316])
            args={24:STATE&255,25:STATE>>8,22:KEY&255,23:KEY>>8,20:FG&255,21:FG>>8,
                18:length&255,19:length>>8,16:to&255,17:to>>8}
            if null is not None:args[null]=args[null+1]=0
            ok=t.call(t.entry,args,to);wire=bytes(t.mem[to:to+7])
            mutable_alias=any(to<start+n and start<to+7 for start,n in ((STATE,28),(CACHE,16)))
            if not mutable_alias:assert ok or wire==before,(cases,kind,t.entry,to,'failure changed output')
            for start,original in ((KEY-8,key_before),(FG-8,fg_before)):
                want=bytearray(original)
                if ok:
                    for n,b in enumerate(wire):
                        if start<=to+n<start+len(want):want[to+n-start]=b
                assert bytes(t.mem[start:start+len(want)])==bytes(want),(cases,kind,'input changed')
            assert bytes(t.bus.image)==t.image and not t.mem[t.symbols['po_error']&65535]
            results.append((ok,wire,t.mem[STATE+27]))
            if null is None:oracle=overlay(key,fg,length,state_match,classes,error)
        assert results[0]==results[1],(cases,kind,key.hex(),fg.hex(),length,changes,results)
        ok,wire,error=results[1]
        if oracle is not None:assert ok and wire==oracle,(cases,kind,'missed/mutated overlay',wire,oracle)
        elif ok:assert int.from_bytes(wire[:2],'little')<32768,(cases,kind,'unsafe overlay')
        cases+=1;kinds[kind]=kinds.get(kind,0)+1
        if ok and int.from_bytes(wire[:2],'little')>=32768:
            selected+=1
            if int.from_bytes(wire[:2],'little')&0xc000==0xc000:virtual_ref+=1
            else:virtual_mac+=1
        elif ok:physical+=1
        else:rejected+=1
        if cases%2048==0:print('PASS actor admission',cases,'cases',flush=True)

    mac_keys=sorted(mac);ref_keys=sorted(refs)
    for match in range(14):
        for t in targets:t.prepare(images[match],match)
        for glyph,fine in mac_keys:
            check(struct.pack('<HH3B',glyph,0,fine,11,0),bytes((match,176)),'all-Mac-match-choices',match)
        for glyph,fine in ref_keys:
            check(struct.pack('<HH3B',0,glyph,fine,0,16),bytes((match,176)),'all-referee-match-choices',match)
        # Corners/edges and priority both sides of the exact drawing rectangle.
        for trial in range(a.fuzz_per_match):
            is_ref=bool(trial&1);glyph,fine=rng.choice(ref_keys if is_ref else mac_keys)
            origin=rng.choice((*range(8),*range(16,33))) if is_ref else rng.randrange(9,17)
            scroll=rng.randrange(256);m=0 if is_ref else glyph;r=glyph if is_ref else 0
            mo=0 if is_ref else origin;ro=origin if is_ref else 0
            choice=refs[glyph,fine] if is_ref else mac[glyph,fine]
            source=sources[match].get((glyph,fine)) if is_ref else None
            relative=source['x'] if source else choice.get('x',0)
            left=origin*8+(relative+8 if is_ref else 0)+176-scroll
            crop=8 if is_ref else 16
            n=rng.choice((0,0,1,2,8,61));fg=bytearray((match,scroll))
            for i in range(n):
                x=rng.randrange(9,240);attr=rng.randrange(8)*32|rng.randrange(4)
                if i==0 and 9<=left+crop<240:x=left+crop
                if trial%4==0:attr|=32;behind_cases+=1
                elif trial%4==1:attr&=~32;front_cases+=1
                fg+=bytes((rng.randrange(32),rng.randrange(256),rng.randrange(8),attr,x))
            if trial%17==0:m,r=1,glyph
            if trial%19==0:fine=8
            if trial%23==0:fg[0]=(match+1)%14
            if trial%29==0:mo=1
            if trial%31==0:ro=255
            if trial%37==0:fg=fg[:-1]
            if trial%41==0:fg=bytearray()
            if trial%43==0 and len(fg)>2:fg[5]|=4
            key=struct.pack('<HH3B',m,r,fine,mo,ro)
            check(key,bytes(fg),'seeded-priority-fuzz',match)
        print('PASS actor admission profile',match,'cases',cases,flush=True)
    for t in targets:t.prepare(images[0],0)
    key=struct.pack('<HH3B',1,0,0,11,0)
    full=bytes((0,176))+bytes((0,0,0,32,100))*61
    for length in (*range(513),1023,32767,65535):
        check(key,full,'all-length-shapes',0,length)
    for glyph,fine in (mac_keys[0],mac_keys[-1]):
        key=struct.pack('<HH3B',glyph,0,fine,11,0)
        for ro in (0,7,8,15,16,32,33,255):
            for mo in (0,8,9,16,17,255):
                altered=struct.pack('<HH3B',glyph,0,fine,mo,ro)
                check(altered,bytes((0,176)),'origin-boundaries',0)
        for offset,value in ((27,1),(27,3),(14,0),(15,255),(23,14),(23,255)):
            fg=bytes((value if offset==23 else 0,176))
            check(key,fg,'state-boundaries',0,changes=((offset,value),))
    for key,fg in ((struct.pack('<HH3B',1,0,0,11,0),bytes((0,176))),
                   (struct.pack('<HH3B',0,169,0,0,16),bytes((0,176))),
                   (struct.pack('<HH3B',1,169,0,11,16),bytes((0,176))),
                   (bytes(7),b'')):
        for to in (*range(KEY-6,KEY+8),*range(FG-6,FG+8),*range(STATE-6,STATE+29)):
            check(key,fg,'input-output-alias',0,to=to);alias_cases+=1
        for null in (24,22,20,16):check(key,fg,'null-input',0,null=null)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    value=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=targets[1].report['compiler'],seed=0x4698201,cases=cases,virtual_selected=selected,
        virtual_Mac=virtual_mac,virtual_referee=virtual_ref,physical_fallback_selected=physical,rejected=rejected,
        cases_by_kind=kinds,seeded_fuzz_per_match=a.fuzz_per_match,front_priority_entries=front_cases,
        behind_priority_entries=behind_cases,input_output_alias_cases=alias_cases,
        actual_C_and_ASM_AVR_and_kernel_SPI=True,independent_priority_geometry_oracle=True,
        ABI_input_output_SPI_and_stack_guards=True,failure_output_unchanged_for_disjoint_reader=True,
        mutable_reader_alias_results_match_C=True,
        maximum_component_stack_bytes=targets[1].stack,reference_component_stack_bytes=targets[0].stack,
        maximum_call_clocks=targets[1].maximum,reference_maximum_call_clocks=targets[0].maximum,
        original_ROM_movement_coverage_added=False,field469_verified=False,whole_bout_pacing_verified=False,
        source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(value,indent=2)+'\n')
    print('PASS actor admission',cases,'cases',selected,'virtual',physical,'fallback',rejected,'rejected',flush=True)


if __name__=='__main__':main()
