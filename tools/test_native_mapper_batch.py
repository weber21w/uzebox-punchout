#!/usr/bin/env python3
"""Verify executed batched MMC2 high latches against pattern-address fetches.

Every output line is compared, not just the queried samples. Captured OAM,
deterministic fuzz, first-eight invisible helpers, flips, top/bottom/fine split,
invalid arguments, IRQ invalidation and bounded background calls are covered.
No whole-game timing or physical handoff proof is inferred from this unit.
"""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from capture_native_display import unpack,metadata
from pose_avr_test_cpu import load,run
from test_native_mapper import reference
ROOT=Path(__file__).resolve().parents[1]


def bg(band,scroll,mode):
    return mode if mode<2 else (band^(scroll>>3)^(band>>2))&1


def viewport(oam,y,top,bottom):
    split=oam[0]+2
    return top if y<split else (top&248)|(bottom&7) if y==split else bottom


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--fuzz',type=int,default=1024);p.add_argument('--smoke',action='store_true');a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    shim=out/'fixture.c';shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_native_prepare_open,po_error,bg_mode,bg_calls,bg_fault;
u8 PO_NativeMapper_BackgroundHigh(u8 band,u8 scroll){
 ++bg_calls;if(bg_fault && bg_calls==bg_fault)return 255;
 return bg_mode<2?bg_mode:(band^(scroll>>3)^(band>>2))&1;
}
''')
    source=ROOT/'src/NativeMapperBatch.s';elf,binary=out/'batch.elf',out/'batch.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-nostdlib','-I'+str(out),
        '-Wl,-e,PO_NativeMapperBatch_Begin',str(source),str(shim),'-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4697701)
    mem=bytearray(65536);work=0x900;oam_at=0x600;maximum_stack=begin_max=query_max=begin_calls=query_calls=0
    active_fault=None;fault_seen=False
    def put(name,value):mem[symbols[name]&65535]=value
    def hook(pc,clock,regs,memory):
        nonlocal fault_seen
        if active_fault and not fault_seen and pc==active_fault[0]:
            fault_seen=True
            if active_fault[1]=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)
    globals_={symbols[n]&65535 for n in ('po_epoch','po_native_prepare_open','po_error','bg_mode','bg_calls','bg_fault')}
    def call(name,args):
        nonlocal maximum_stack,begin_max,query_max,begin_calls,query_calls
        regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clocks,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,instruction_hook=hook,max_steps=2000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351
        allowed=set(range(0x20,0x60))|set(range(0x1000,4352))|globals_
        if name.endswith('Begin'):allowed|=set(range(work,work+240))|{work+348,work+358}|set(range(work+368,work+432))
        assert set(writes)<=allowed,(name,set(writes)-allowed)
        stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        if name.endswith('Begin'):begin_calls+=1;begin_max=max(begin_max,clocks)
        else:query_calls+=1;query_max=max(query_max,clocks);assert set(writes)<=set(range(0x20,0x60))
        return final[24],clocks
    def prepare(oam,height,top,bottom,mode=2,epoch=77):
        nonlocal mem
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[oam_at-1:oam_at+257]=b'\xa5'+oam+b'\xa5'
        mem[work-1:work+449]=b'\xa5'*450;put('po_epoch',epoch);put('po_native_prepare_open',1);put('bg_mode',mode)
        args={24:work&255,25:work>>8,22:432&255,23:432>>8,20:oam_at&255,21:oam_at>>8,18:height,16:top,14:bottom}
        result,clocks=call('PO_NativeMapperBatch_Begin',args)
        assert mem[oam_at-1:oam_at+257]==b'\xa5'+oam+b'\xa5'
        assert mem[work-1]==mem[work+448]==165 and mem[work+432:work+448]==b'\xa5'*16
        return result,clocks,args
    fields=[];capture=ROOT/'build/native-roster-display-v54';manifest=json.loads(bind(capture/'validation.json'));assert manifest['passed'] and manifest['original_ROM_executed']
    for path,h in manifest['source_bindings'].items():bind(Path(path),h)
    seen=set()
    for c in manifest['cases']:
        path=capture/c['snapshot_file'];bind(path,c['sha256']);snapshots=unpack(path)
        for i in sorted({0,len(snapshots)-1,*[rng.randrange(len(snapshots)) for _ in range(4)]}):
            snap=snapshots[i];m=metadata(snap);key=(snap[2048:2304],16 if m['control']&32 else 8,m['top_scroll'],m['bottom_scroll'])
            if key not in seen:seen.add(key);fields.append((*key,2,'captured'))
    captured=len(fields)
    for i in range(a.fuzz):
        oam=bytearray(rng.randbytes(256));height=8 if i&1 else 16
        for s in range(64):
            if rng.randrange(3)==0:oam[s*4+1]=rng.choice((252,253,254,255))
            if rng.randrange(2):oam[s*4]=rng.choice((0,239,240,248,255,rng.randrange(240)))
        fields.append((bytes(oam),height,rng.randrange(256),rng.randrange(256),i%3,'fuzz'))
    # Seven versus eight invisible sprites, including an offscreen-X trigger:
    # original evaluation depends on Y/order, not visual opacity or X.
    for y in range(1,241):
        for count in (7,8):
            for height in (8,16):
                oam=bytearray((255,0,0,0))*64
                for i in range(count):oam[i*4:i*4+4]=bytes((y-1,0,0,255))
                oam[count*4:count*4+4]=bytes((y-1,253 if y&1 else 255,128 if y&2 else 0,0))
                fields.append((bytes(oam),height,y&255,(y*13)&255,(y+count)%3,'first-eight'))
    if a.smoke:fields=fields[:3]+fields[captured:captured+3]+fields[-4:]
    checked=queries=0;totals={};bg_max=0
    for index,(oam,height,top,bottom,mode,label) in enumerate(fields):
        ok,clocks,args=prepare(oam,height,top,bottom,mode);assert ok,(index,label,'Begin rejected')
        values=bytes(mem[work+398:work+428]);want=[]
        for y in range(1,241):
            inherited=bg((y-1)>>3,viewport(oam,y-1,top,bottom),mode)
            expected=reference(oam,y,height)[inherited<<1]>>1;actual=(values[(y-1)>>3]>>((y-1)&7))&1
            assert actual==expected,(index,label,y,height,actual,expected);want.append(expected);checked+=1
        count=mem[symbols['bg_calls']&65535];assert count<=31;bg_max=max(bg_max,count)
        assert mem[work+428:work+432]==bytes((height|128,77,oam_at&255,oam_at>>8)) and mem[work+368:work+370]==bytes((top,bottom))
        assert mem[work+348]==mem[work+358]==0 and mem[work+240:work+348]==b'\xa5'*108
        points=range(1,241) if a.smoke or index<4 else (1,8,16,80,88,136,176,223,239,240)
        for y in points:
            before=bytes(mem[work-1:work+449]);old_oam=bytes(mem[oam_at:oam_at+256])
            got,_=call('PO_NativeMapperBatch_LineHigh',{24:work&255,25:work>>8,22:oam_at&255,23:oam_at>>8,20:y,18:height,16:top,14:bottom})
            assert got==want[y-1] and mem[work-1:work+449]==before and mem[oam_at:oam_at+256]==old_oam;queries+=1
        totals[label]=totals.get(label,0)+clocks
        if (index+1)%128==0:print('PASS batched mapper fields',index+1,'lines',checked,flush=True)
    # Invalid setup parameters do not touch even an existing cache/scratch.
    oam=bytes((255,0,0,0))*64;ok,_,args=prepare(oam,16,176,139);assert ok;context=bytes(mem);invalid=0
    for patch in ({24:0,25:0},{20:0,21:0},{22:175,23:1},{18:0},{18:9},{20:work&255,21:work>>8},
                  {20:(work-100)&255,21:(work-100)>>8},{20:(work+431)&255,21:(work+431)>>8},
                  {24:255,25:255},{20:255,21:255}):
        mem[:]=context;before=bytes(mem[work-1:work+449]);assert not call('PO_NativeMapperBatch_Begin',{**args,**patch})[0]
        assert mem[work-1:work+449]==before;invalid+=1
    query={24:work&255,25:work>>8,22:oam_at&255,23:oam_at>>8,20:80,18:16,16:176,14:139}
    for patch in ({24:0,25:0},{22:0,23:0},{20:0},{20:241},{18:8},{18:9},{16:175},{14:138}):
        mem[:]=context;assert call('PO_NativeMapperBatch_LineHigh',{**query,**patch})[0]==255;invalid+=1
    for slot,value in (('po_epoch',78),('po_native_prepare_open',0)):
        mem[:]=context;put(slot,value);assert call('PO_NativeMapperBatch_LineHigh',query)[0]==255;invalid+=1
    # Failure during a real background callback never publishes cache height.
    mem[:]=context;put('bg_calls',0);put('bg_fault',1);assert not call('PO_NativeMapperBatch_Begin',{**args,18:8})[0] and not mem[work+428];invalid+=1
    faults=0
    for event in ('epoch','close'):
        mem[:]=context;put('bg_calls',0);active_fault=(symbols['PO_NativeMapper_BackgroundHigh'],event);fault_seen=False
        assert not call('PO_NativeMapperBatch_Begin',{**args,18:8})[0] and fault_seen and not mem[work+428];faults+=1;active_fault=None
    query_lpm=next(pc for pc,op in sorted(program.items()) if symbols['PO_NativeMapperBatch_LineHigh']<=pc<symbols['PO_NativeMapperBatch_LineHigh']+200 and op[0]=='lpm')
    for event in ('epoch','close'):
        mem[:]=context;active_fault=(query_lpm,event);fault_seen=False
        assert call('PO_NativeMapperBatch_LineHigh',query)[0]==255 and fault_seen;faults+=1;active_fault=None
    # Epoch wrap must fail the old cache, then a fresh Begin can use epoch0.
    ok,_,args=prepare(oam,16,176,139,epoch=255);assert ok;put('po_epoch',0)
    assert call('PO_NativeMapperBatch_LineHigh',query)[0]==255
    assert call('PO_NativeMapperBatch_Begin',args)[0] and mem[work+429]==0
    # Refresh an existing arena with the SAME pointer and epoch. Old FE/FD
    # bits and glyph memo valid bytes must not survive a new snapshot.
    reuse_cases=0
    for height,mode,active in ((8,0,False),(16,1,True),(8,1,False)):
        changed=bytearray((255,0,0,0))*64
        if active:
            for i in range(8):changed[4*i:4*i+4]=bytes((79,253,0,255))
        mem[oam_at:oam_at+256]=changed;put('bg_mode',mode);put('bg_calls',0);put('po_epoch',0);put('po_native_prepare_open',1)
        mem[work+348]=mem[work+358]=167
        assert call('PO_NativeMapperBatch_Begin',{**args,18:height})[0]
        values=bytes(mem[work+398:work+428])
        for y in range(1,241):
            inherited=bg((y-1)>>3,viewport(changed,y-1,176,139),mode)
            assert (values[(y-1)>>3]>>((y-1)&7))&1==reference(changed,y,height)[inherited<<1]>>1
        assert mem[work+348]==mem[work+358]==0;reuse_cases+=1
    for path in (Path(__file__),source,ROOT/'src/NativeMapperBatch.h',ROOT/'tools/test_native_mapper.py',
                 ROOT/'tools/compile_spi_fight_latch_candidates.py',ROOT/'tools/pose_avr_test_cpu.py',shim,elf,binary):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,smoke_only=a.smoke,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        fields=len(fields),captured_distinct_fields=captured,fuzz_fields=a.fuzz,all_Y_first_eight_fields=960,
        pattern_address_line_comparisons=checked,actual_query_comparisons=queries,invalid_cases=invalid,background_IRQ_faults=faults,
        maximum_background_calls=bg_max,begin_calls=begin_calls,query_calls=query_calls,maximum_begin_clocks=begin_max,
        maximum_query_clocks=query_max,maximum_component_stack_bytes=maximum_stack,begin_clocks_by_kind=totals,
        same_pointer_epoch_reinitializations=reuse_cases,
        workspace_bytes=432,metadata_cache_offset=432,new_static_SRAM_bytes=0,new_SPI_bytes=0,
        actual_AVR_and_physical_stack=True,ABI_OAM_and_workspace_guards=True,whole_field_deadline_verified=False,
        source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS batched mapper',len(fields),'fields',checked,'lines; max clocks',begin_max,query_max,flush=True)


if __name__=='__main__':main()
