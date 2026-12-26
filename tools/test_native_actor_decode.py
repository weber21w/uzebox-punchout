#!/usr/bin/env python3
"""Execute C and ASM actor decoders, including clipped and physical programs.

Checks all Mac glyph/fine addresses, all referee class/fine/match choices,
every right-clip request, malformed arguments, resident metadata samples and
synthetic physical programs with an independent predictive-byte oracle.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from native_cache_spi import CacheSPI
from native_row_predict import decode, encode
from native_source_graph import metadata_graph
from pose_avr_test_cpu import load, run
from test_native_row_predict_avr import result_bytes

ROOT=Path(__file__).resolve().parents[1]
STATE, CACHE, OUT=0x640,0x800,0x700


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('reference','prepared','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    rng=random.Random(0x4697901)

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert expected is None or expected==actual,path
        assert bindings.get(str(path),actual)==actual,path
        bindings[str(path)]=actual;return raw

    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for path,expected in v['source_bindings'].items():bind(path,expected)
        return v

    class Target:
        def __init__(self,path,entry):
            self.report=report(path/'validation.json');self.entry=entry
            bind(path/'rows.elf');self.program,self.symbols=load(path/'rows.elf')
            self.flash=bind(path/'rows.bin').ljust(65536,b'\0');self.stack=self.maximum=self.calls=0

        def put(self,name,value):self.mem[self.symbols[name]&65535]=value

        def call(self,name,args,to=OUT):
            registers={r:rng.randrange(256) for r in (*range(2,18),28,29)}
            registers.update(args);final={}
            _,clocks,_,writes,_=run(self.program,self.symbols[name],self.mem,0,0,0,0,
                registers=registers,registers_out=final,flash=self.flash,hardware_stack=True,
                io_read=self.bus.read,io_write=self.bus.write,max_steps=2000000)
            assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29))
            assert self.mem[0x5d]|self.mem[0x5e]<<8==4351
            assert self.bus.port&16 and self.bus.pending is None and not self.bus.stores
            assert not self.mem[self.symbols['po_error']&65535]
            low,high=(self.symbols[n]&65535 for n in ('__data_start','__bss_end'))
            allowed=set(range(0x20,0x60))|set(range(low,high))|set(range(STATE,STATE+28))
            allowed|=set(range(CACHE,CACHE+16))|set(range(to,to+16))|set(range(0xf00,4352))
            assert set(writes)<=allowed,(name,set(writes)-allowed)
            stack=[at for at in writes if at>=0xf00]
            self.stack=max(self.stack,4352-min(stack) if stack else 0)
            self.maximum=max(self.maximum,clocks);self.calls+=1
            return bool(final[24])

        def prepare(self,image,match):
            self.image=image;self.mem=bytearray(65536);self.mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
            self.mem[0x22]=0xb5
            low,high=(self.symbols[n]&65535 for n in ('__data_start','__data_end'))
            if high>low:self.mem[low:high]=self.flash[self.symbols['__data_load_start']:self.symbols['__data_load_end']]
            self.put('po_epoch',77);self.put('po_opponent',match);self.put('po_native_prepare_open',1)
            self.mem[STATE-1:STATE+29]=b'\xa5'*30;self.mem[CACHE-1:CACHE+17]=b'\xa5'*18
            self.bus=CacheSPI(bytearray(image),self.mem)
            self.call('PO_TableReset',{})
            assert self.call('PO_NativeDirectMetadata_Init',{24:STATE&255,25:STATE>>8,22:CACHE&255,23:CACHE>>8})
            self.context=bytes(self.mem[STATE:STATE+28]);self.cache=bytes(self.mem[CACHE:CACHE+16])

    targets=[Target(a.reference,'PO_NativeReferee_Decode'),Target(a.prepared,'PO_NativeActor_Decode')]
    kinds={};accepted=rejected=cases=physical=0;physical_flags=set()

    def compare(address,size=0,count=0,index=0,kind='virtual',expected='C',state_change=(),null=None):
        nonlocal cases,accepted,rejected,physical
        results=[]
        for t in targets:
            t.mem[STATE:STATE+28]=t.context;t.mem[CACHE:CACHE+16]=t.cache
            t.mem[OUT-1:OUT+17]=b'\xa5'*18
            for offset,value in state_change:t.mem[STATE+offset]=value
            args={24:STATE&255,25:STATE>>8,22:address&255,23:address>>8,
                20:size,18:count,16:index,14:OUT&255,15:OUT>>8}
            if null is not None:args[null]=args[null+1]=0
            state_before=bytes(t.mem[STATE:STATE+28])
            ok=t.call(t.entry,args);value=bytes(t.mem[OUT:OUT+16])
            assert ok or value==b'\xa5'*16,(kind,'failure wrote output')
            assert t.mem[OUT-1]==t.mem[OUT+16]==t.mem[STATE-1]==t.mem[STATE+28]==165
            assert t.mem[CACHE-1]==t.mem[CACHE+16]==165 and bytes(t.bus.image)==t.image
            if address&32768:assert bytes(t.mem[STATE:STATE+28])==state_before
            results.append((ok,value))
        assert results[0]==results[1],(kind,address,size,count,index,results)
        if expected!='C':
            assert results[1]==(expected is not None,expected if expected is not None else b'\xa5'*16),(kind,'independent oracle')
        cases+=1;accepted+=results[1][0];rejected+=not results[1][0];kinds[kind]=kinds.get(kind,0)+1
        if not address&32768:physical+=1

    # Enumerate all Mac addresses through the API's512-class upper bound,
    # including blank/unsupported roots. Current classes/Select decide validity.
    image_path=ROOT/'build/native-referee-ready-allocated-v75'
    images={m:bind(image_path/f'fight-{m:02}.bin') for m in range(14)}
    for t in targets:t.prepare(images[0],0)
    for glyph in range(513):
        for fine in range(8):compare(0x8000|(glyph<<3)|fine,kind='Mac-all-glyph-fine')
    choices=json.loads(bind(ROOT/'build/native-referee-font-v76/choices.json'))
    rows=sorted({(c['class_id'],c['fine']) for c in choices});assert len(rows)==368
    for match in range(14):
        for t in targets:t.prepare(images[match],match)
        for glyph,fine in rows:compare(0xc000|(glyph<<3)|fine,kind='referee-all-match-glyph-fine')
        # Resident physical programs: choose reproducible samples spread over
        # the complete program graph and include every observed flag shape.
        layout=json.loads(bind(image_path/f'fight-{match:02}.json'))
        stream=b''.join(images[match][s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        programs=metadata_graph(stream)['programs'];selected=set()
        for i in range(16):
            at,size,count=programs[i*(len(programs)-1)//15]
            selected.add((at,size,count,0));selected.add((at,size,count,count-1))
        shapes=set()
        for at,size,count in programs:
            for index,row in enumerate(decode(stream[20+at:20+at+size],count)):
                value=result_bytes(row);shape=value[15]
                if shape not in shapes:selected.add((at,size,count,index));shapes.add(shape)
        for at,size,count,index in sorted(selected):
            value=bytearray(result_bytes(decode(stream[20+at:20+at+size],count)[index]))
            physical_flags.add(value[15])
            if value[15]&2:value[12]=(value[12]+8)&255
            if value[15]&4:value[13]=(value[13]+8)&255
            compare(at,size,count,index,'physical-resident',bytes(value))
        print('PASS actor decode profile',match,'cases',cases,flush=True)
    for t in targets:t.prepare(images[0],0)
    for glyph,fine in rows:
        for size in range(1,66):compare(0xc000|(glyph<<3)|fine,size,kind='referee-all-clip-requests')
    for glyph in (0,1,168,169,214,215,243,244,512):
        for tag in (0x8000,0xc000):
            address=tag|(glyph<<3)|7
            for size,count,index in ((0,1,0),(0,0,1),(66,0,0),(255,0,0),(1,0,0)):
                compare(address,size,count,index,'invalid-virtual-arguments')
            compare(address,kind='error-state',state_change=((27,1),))
            compare(address,kind='class-bound',state_change=((14,0),(15,0)))
            for null in (24,14):compare(address,kind='null-input',null=null)
    for address in (0,1,32767,32768,49151,49152,65535):
        for size,count,index in ((0,0,0),(1,0,0),(1,9,0),(1,1,1)):
            compare(address,size,count,index,'address-count-boundary')
    # Synthetic metadata payloads use the actual scattered SPI segments and
    # unchanged header. This tests placement wrap at248..255, both actors,
    # all flags and complete physical decoding, without altering release data.
    layout=json.loads(bind(image_path/'fight-00.json'));segments=layout['native_row_lookup']['segments']
    first_stream=b''.join(images[0][s['address']:s['address']+s['bytes']] for s in segments)
    logical_size=struct.unpack_from('<H',first_stream,8)[0]
    at=logical_size-256
    for trial in range(128):
        count=1+trial%8;payload_rows=[]
        for n in range(count):
            draws_count=(trial+n)%3;has_spi=bool((trial+n)&1);ko=bool(has_spi and draws_count and trial%7==0)
            spi=(rng.randrange(131072),rng.randrange(131072),rng.randrange(256),bool(trial&2)) if has_spi else None
            draws=[(rng.randrange(1,1<<(14+slot)),rng.choice((rng.randrange(256),248,249,250,251,252,253,254,255))) for slot in range(draws_count)]
            payload_rows.append(dict(ko=ko,draws=draws,spi=spi))
        payload=encode(payload_rows);assert len(payload)<=256
        image=bytearray(images[0]);offset=20+at
        for value in payload:
            begin=0
            for segment in segments:
                if offset<begin+segment['bytes']:
                    image[segment['address']+offset-begin]=value;break
                begin+=segment['bytes']
            else:raise AssertionError('synthetic payload exceeds physical segments')
            offset+=1
        for t in targets:t.prepare(bytes(image),0)
        index=trial%count;value=bytearray(result_bytes(payload_rows[index]));physical_flags.add(value[15])
        if value[15]&2:value[12]=(value[12]+8)&255
        if value[15]&4:value[13]=(value[13]+8)&255
        compare(at,len(payload),count,index,'physical-synthetic',bytes(value))
        for size,n,selected in ((0,count,index),(len(payload)-1,count,index),(len(payload),0,0),(len(payload),9,0),(len(payload),count,count)):
            compare(at,size,n,selected,'physical-malformed')
    for path in (Path(__file__),ROOT/'tools/native_row_predict.py',ROOT/'tools/native_source_graph.py',ROOT/'tools/test_native_row_predict_avr.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected,path
    value=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=targets[1].report['compiler'],seed=0x4697901,cases=cases,accepted=accepted,rejected=rejected,
        physical_program_cases=physical,physical_flag_values=sorted(physical_flags),cases_by_kind=kinds,
        actual_C_and_ASM_AVR_and_kernel_SPI=True,all_Mac_glyph_fine_addresses=4104,
        all_referee_glyph_fine_match_cases=5152,all_referee_clip_requests=23920,
        ABI_input_output_and_SPI_guards=True,failure_output_unchanged=True,
        maximum_component_stack_bytes=targets[1].stack,reference_component_stack_bytes=targets[0].stack,
        maximum_call_clocks=targets[1].maximum,new_static_SRAM_bytes=0,new_SPI_bytes=0,
        original_ROM_movement_coverage_added=False,field469_verified=False,whole_bout_pacing_verified=False,
        source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(value,indent=2)+'\n')
    print('PASS actor decode',cases,'cases',accepted,'accepted',rejected,'rejected',flush=True)


if __name__=='__main__':main()
