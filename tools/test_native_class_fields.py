#!/usr/bin/env python3
"""Compare executed whole-field traversal against v96 with a real test callback.

The callback supplies the canonical blank fallback and captures each11B row
in caller RAM. It is compiled into an unused flash gap; no production call,
return or instruction is replaced. This isolates field traversal from native
FG Fill/Push, which are covered separately by the complete pipeline suites.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
from avr_tools import tool
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack,metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
ROWS,READER,SOURCE,CONTEXT,OAM,WORK,EVENTS=0x200,0x840,0x880,0x8a0,0x900,0xa20,0xde0
CALLBACK=0xe790
SHIM='''.section .native_class_test,"ax",@progbits
.global PO_ClassTest_Visit
.type PO_ClassTest_Visit,@function
PO_ClassTest_Visit:
 movw r30,r24
 tst r20
 brne 1f
 ld r24,Z+
 ld r25,Z
 movw r30,r18
 st Z+,r24
 st Z+,r25
 st Z+,r1
 st Z+,r1
 adiw r30,4
 ldi r24,88
 st Z,r24
 rjmp 3f
1:
 ldd r26,Z+2
 ldd r27,Z+3
 subi r22,80
 ldi r24,11
 mul r22,r24
 add r26,r0
 adc r27,r1
 clr r1
 movw r30,r18
 ldi r25,11
2:
 ld r24,Z+
 st X+,r24
 dec r25
 brne 2b
3:
 ldi r24,1
 ret
.size PO_ClassTest_Visit,.-PO_ClassTest_Visit
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('reference','prepared','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(path));assert d['passed'],path
        for q,h in d['source_bindings'].items():bind(q,h)
        return d
    shim=a.output/'callback.s';shim.write_text(SHIM);bind(shim)
    elf=a.output/'callback.elf';binary=a.output/'callback.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',
        '-Wl,-e,PO_ClassTest_Visit,--section-start=.native_class_test='+hex(CALLBACK),str(shim),'-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-j','.native_class_test','-O','binary',str(elf),str(binary)],check=True)
    callback,cs=load(elf);raw=bind(binary);bind(elf);assert cs['PO_ClassTest_Visit']==CALLBACK
    assert CALLBACK+len(raw)<=0xe800
    rng=random.Random(0x4699702);digest=hashlib.sha256();stats=[];stack=[0,0];reused_total=0
    targets=[]
    for folder in (a.reference,a.prepared):
        d=report(folder/'validation.json');program,symbols=load(folder/'rows.elf');bind(folder/'rows.elf')
        flash=bytearray(bind(folder/'rows.bin').ljust(65536,b'\0'))
        # The diagnostic callback occupies no existing code/data section.
        for line in subprocess.check_output([tool('avr-size'),'-A',str(folder/'rows.elf')],text=True).splitlines():
            v=line.split()
            if len(v)==3 and (v[0]=='.text' or v[0].startswith('.native_')):
                n,at=map(int,v[1:]);assert at+n<=CALLBACK or at>=CALLBACK+len(raw),(v,folder)
        assert not set(program)&set(callback)
        program.update(callback);flash[CALLBACK:CALLBACK+len(raw)]=raw
        targets.append((d,program,symbols,bytes(flash)))
    capture=ROOT/'build/native-roster-display-v54';c=report(capture/'validation.json')
    cases=[];snaps={}
    for row in c['cases']:
        key=(row['match'],row['profile']);path=capture/row['snapshot_file'];bind(path,row['sha256']);snaps[key]=unpack(path)
        for index in (0,rng.randrange(len(snaps[key]))):cases.append((*key,index,None))
    captured=len(cases)
    for i in range(64):
        match=i%14;profile='pressure' if i&1 else 'defense'
        cases.append((match,profile,rng.randrange(len(snaps[match,profile])),i))
    def execute(target,index,image,oam,height,top,bottom,low,high,match,tired):
        nonlocal reused_total
        desc,program,symbols,flash=target;mem=bytearray(65536)
        start,end,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
        mem[start:end]=flash[symbols['__data_load_start']:symbols['__data_load_start']+end-start]
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
        spans=((ROWS,1584),(READER,28),(SOURCE,8),(CONTEXT,4),(OAM,256),(WORK,448),(EVENTS,18))
        for at,n in spans:mem[at-1:at+n+1]=b'\xa5'*(n+2)
        mem[OAM:OAM+256]=oam;mem[SOURCE:SOURCE+8]=struct.pack('<H6B',OAM,80,height,low,high,match,bottom)
        for n,v in (('po_opponent',match),('po_epoch',77),('po_native_prepare_open',1)):mem[symbols[n]&65535]=v
        bus=CacheSPI(bytearray(image),mem);rows=[];reuse_rows=[]
        def hook(pc,clock,registers,memory):
            if pc==CALLBACK and registers[20]:
                at=registers[18]|registers[19]<<8;rows.append(bytes(memory[at:at+11]))
            if index and pc==symbols['PO_NativeFightRows_ClassReuse']:
                frame=registers[28]|registers[29]<<8;y=memory[frame+38]
                reuse_rows.append(bool(y&7 and memory[frame+1]==memory[frame+36] and registers[24]==memory[frame+35]))
        def call(name,args,visit=False):
            saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={}
            _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,
                flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,
                instruction_hook=hook if visit else None,max_steps=3000000)
            assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),name
            assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little') and bus.port&16 and bus.pending is None
            allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(0xf00,4352))
            for at,n in spans:allowed|=set(range(at,at+n))
            assert set(reads)<=allowed and set(writes)<=allowed,(name,set(reads)-allowed,set(writes)-allowed)
            for at,n in spans:assert mem[at-1]==mem[at+n]==165,(name,at)
            assert not bus.stores and bytes(bus.image)==image
            used=[at for at in writes if at>=0xf00]
            if visit:stack[index]=max(stack[index],4352-min(used) if used else 0)
            return bool(final[24]),cost
        call('PO_TableReset',{})
        assert call('PO_NativeFieldBatch_Begin',{24:WORK&255,25:WORK>>8,22:192,23:1,20:OAM&255,21:OAM>>8,18:height,16:top,14:bottom})[0]
        assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
        assert call('PO_NativeForeground_Events',{24:SOURCE&255,25:SOURCE>>8,22:EVENTS&255,23:EVENTS>>8})[0]
        mem[WORK+388:WORK+391]=EVENTS.to_bytes(2,'little')+bytes(1)
        mem[CONTEXT:CONTEXT+4]=mem[READER+18:READER+20]+ROWS.to_bytes(2,'little')
        source=bytes(mem[SOURCE:SOURCE+8]);ctx=bytes(mem[CONTEXT:CONTEXT+4])
        ok,cost=call('PO_NativeFightRows_Visit',{24:READER&255,25:READER>>8,22:SOURCE&255,23:SOURCE>>8,
            20:top,18:tired,16:WORK&255,17:WORK>>8,14:192,15:1,12:(CALLBACK//2)&255,13:CALLBACK//512,
            10:CONTEXT&255,11:CONTEXT>>8},True)
        assert mem[SOURCE:SOURCE+8]==source and mem[OAM:OAM+256]==oam and mem[CONTEXT:CONTEXT+4]==ctx
        assert b''.join(rows)==mem[ROWS:ROWS+11*len(rows)]
        if ok:assert len(rows)==144
        if index:reused_total+=sum(reuse_rows)
        return ok,bytes(mem[ROWS:ROWS+1584]),bytes(mem[READER+27:READER+28]),len(rows),sum(reuse_rows),cost
    images={i:bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{i:02}.bin') for i in range(14)}
    positions=shadow_addresses()
    for number,(match,profile,snap_index,synth) in enumerate(cases):
        snap=snaps[match,profile][snap_index];m=metadata(snap);oam=bytearray(snap[2048:2304])
        height=16 if m['control']&32 else 8;top=m['top_scroll'];bottom=m['bottom_scroll'];low=m['low_fe'];high=m['high_fe']
        if synth is not None:
            # Change mapper helpers without modifying the known actor tiles.
            oam[0]=rng.choice((0,78,79,80,86,87,88,134,135,190,191,215,216,222,223,237,253,254,255))
            for i in (1,2):oam[i*4:i*4+4]=bytes((rng.randrange(256),rng.choice((0,253,254,255)),rng.randrange(256),rng.choice((0,8,9,239,240,255))))
            if synth%4==0:height=8 if height==16 else 16
            if synth%4==1:top^=rng.randrange(1,8);bottom^=rng.randrange(1,8)
            if synth%4==2:top=rng.randrange(256);bottom=rng.randrange(256)
        image=bytearray(images[match]);image[7962:8173]=bytes(snap[at-8192] for at in positions);image=bytes(image)
        got=[execute(t,i,image,bytes(oam),height,top,bottom,low,high,match,number&1) for i,t in enumerate(targets)]
        assert got[0][:4]==got[1][:4],(number,match,profile,snap_index,synth,[(v[0],v[3],v[4]) for v in got])
        digest.update(bytes((got[0][0],))+got[0][1]+got[0][2])
        stats.append(dict(match=match,profile=profile,snapshot=snap_index,synthetic=synth is not None,
            accepted=got[0][0],rows=got[0][3],reused=got[1][4],reference_clocks=got[0][5],candidate_clocks=got[1][5]))
        if (number+1)%14==0:print('PASS whole-field class differential',number+1,'reused',reused_total,flush=True)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=targets[1][0]['compiler'],seed=0x4699702,
        captured_fields=captured,synthetic_fields=64,fields=len(stats),accepted_fields=sum(c['accepted'] for c in stats),
        matching_completed_rows=sum(c['rows'] for c in stats),reused_rows=reused_total,maximum_visit_stack_bytes=stack,
        real_compiled_callback=True,callback_only_in_unused_flash=True,no_production_instruction_replaced=True,
        complete_command_pipeline=False,canonical_blank_fallback_callback=True,actual_AVR_and_kernel_SPI=True,
        immutable_inputs_and_SPI=True,ABI_and_memory_guards=True,result_sha256=digest.hexdigest(),cases=stats,
        original_ROM_movement_coverage_added=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS whole-field class differential',len(stats),'accepted',result['accepted_fields'],'rows',result['matching_completed_rows'],'reused',reused_total,flush=True)

if __name__=='__main__':main()
