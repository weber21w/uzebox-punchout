#!/usr/bin/env python3
"""Exact checked paired Init against original derived C on real AVR/kernel SPI."""
import argparse,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
from build_native_paired_renderer_avr import pair_init
ROOT=Path(__file__).resolve().parents[1]
PLAN,CMD,PAIR,RECORDS,FG,WORK,BATCH=0x200,0x240,0x2a0,0x300,0x330,0x400,0x600

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    alloc=json.loads(bind(ROOT/'build/native-field-reuse-allocated-v106/validation.json'));assert alloc['passed']
    for path,h in alloc['source_bindings'].items():bind(path,h)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    reference=out/'NativePairPlanInitReference.c';reference.write_text(pair_init());bind(reference)
    shim=out/'io.c';shim.write_text('''#include <uzebox.h>
#include <stddef.h>
#include "NativeFightPlan.h"
#include "PunchOutNativeSourcePair.h"
_Static_assert(sizeof(PO_NativeFightPlan)==13 && sizeof(PO_NativeDirectCommands)==50 && offsetof(PO_NativeDirectCommands,capacity)==46 && offsetof(PO_NativeDirectCommands,error)==42 && sizeof(PO_NativeSourcePair)==42 && offsetof(PO_NativeSourcePair,pixels)==20 && offsetof(PO_NativeSourcePair,tags)==28 && sizeof(PO_NativeDirectRecords)==16 && offsetof(PO_NativeDirectRecords,rows)==10 && offsetof(PO_NativeDirectRecords,match)==13 && sizeof(PO_NativeForegroundRows)==6,"paired Init ASM ABI");
volatile u8 po_epoch,po_native_prepare_open,po_native_source_front;
volatile u8 plan_fail_read,plan_read_count;
u8 PO_NativeSourcePair_Front(void){return po_native_source_front;}
#define PO_NativeSourceCache_Read plan_raw_read
#include "PlayableNativeSourceCache.c"
#undef PO_NativeSourceCache_Read
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){u8 ok=plan_raw_read(at,to,n);++plan_read_count;return plan_fail_read?0:ok;}
''');bind(shim)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DPO_NATIVE_ROW_STORAGE=1','-DSPIRAM_RELAX_GUARD=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        h=out/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);sources=[reference if kind=='C' else ROOT/'src/NativePairPlanInit.s',ROOT/'src/PunchOutNativeForegroundRows.c',shim,ROOT/'src/NativeSourceWrite22.s',ROOT/'kernel/spiram.s'];objs=[]
        for source in sources:
            bind(source);obj=folder/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
            subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objs.append(obj)
        elf=folder/'init.elf';binary=folder/'init.bin';roots='-Wl,--gc-sections,--relax,-e,PO_NativeFightPlan_Init,-u,__data_start,-u,__data_end,-u,__bss_end'
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-mcall-prologues','-flto','-nostdlib',roots,*map(str,objs),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf);targets.append((kind,program,symbols,flash))
    rng=random.Random(0x46910901);images={};states={};counts=Counter();digest=hashlib.sha256();maxstack=Counter();costs=[];cases=0
    for c in alloc['cases']:images[c['match']]=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{c["match"]:02}.bin',c['sha256'])
    def packed(v,n=2):return v.to_bytes(n,'little')
    def fixture(m,buffer=0,capacity=90):
        data=bytearray(b'\xa5'*0x700);raw=images[m][31232:31262]
        data[CMD:CMD+50]=bytes(50);data[CMD:CMD+4]=packed(PAIR)+packed(BATCH);data[CMD+4:CMD+8]=raw[17:19]+raw[20:22];data[CMD+46]=capacity
        data[PAIR:PAIR+42]=bytes(42);data[PAIR:PAIR+4]=packed(RECORDS)+packed(WORK)
        for offset,at in ((4,8),(8,11),(12,14),(20,8),(28,11)):data[PAIR+offset:PAIR+offset+4]=raw[at:at+3]+b'\0'
        data[PAIR+24:PAIR+28]=packed(0x12345,4);data[PAIR+32:PAIR+36]=packed(0x17345,4)
        data[RECORDS:RECORDS+16]=bytes(16);data[RECORDS+10:RECORDS+12]=raw[26:28];data[RECORDS+13]=m
        data[FG:FG+6]=raw[23:26]+bytes((0,91,1))
        return data
    def compare(label,m=11,buffer=0,capacity=90,mutations=(),raw_change=None,to=PLAN,foreground=FG,commands=CMD,opened=1,owner=None,epoch=91,fail=0,event=None,expected=None,no_spi=False):
        nonlocal cases
        data=fixture(m,buffer,capacity);raw=bytearray(images[m])
        for at,value in mutations:data[at:at+len(value)]=value
        if raw_change is not None:at,value=raw_change;raw[at:at+len(value)]=value
        results=[];clocks=[]
        for kind,program,symbols,flash in targets:
            mem=bytearray(65536);mem[0x120:0x700]=data[0x120:];mem[0x5d:0x5f]=packed(4351);mem[0x22]=0xb5
            ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            def put(n,v):mem[symbols[n]&65535]=v
            put('po_epoch',epoch);put('po_native_prepare_open',opened);put('po_native_source_front',buffer^1 if owner is None else owner);put('plan_fail_read',fail)
            bus=CacheSPI(bytearray(raw),mem);seen=False
            def read(at,t):
                nonlocal seen
                value=bus.read(at,t)
                if at==0x4e and event and not seen and len(bus.reads)>=event[0]:
                    seen=True
                    if event[1]=='epoch':put('po_epoch',(epoch+1)&255)
                    elif event[1]=='close':put('po_native_prepare_open',0)
                    else:put('po_native_source_front',(buffer^1)^1)
                return value
            saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update({24:to&255,25:to>>8,22:commands&255,23:commands>>8,20:foreground&255,21:foreground>>8,18:buffer});final={};before=bytes(mem[0x120:0x700])
            _,clock,_,writes,reads=run(program,symbols['PO_NativeFightPlan_Init'],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000000,io_read=read,io_write=bus.write)
            assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==packed(4351),(label,kind,'ABI')
            ok=final[24];after=bytes(mem[0x120:0x700]);wanted=bytearray(before)
            if ok:wanted[to-0x120:to-0x120+13]=mem[to:to+13]
            assert after==wanted,(label,kind,'atomic/readonly')
            writable=set(range(0x20,0x60))|set(range(ds,symbols['__bss_end']&65535))|set(range(to,to+13))|set(range(0xf00,4352))
            assert set(writes)<=writable,(label,kind,'write bounds',sorted(set(writes)-writable))
            assert set(reads)<=(writable|set(range(0x120,0x700))),(label,kind,'read bounds',sorted(set(reads)-writable-set(range(0x120,0x700))))
            stack=[x for x in writes if x>=0xf00];maxstack[kind]=max(maxstack[kind],4352-min(stack) if stack else 0)
            assert bus.port&16 and bus.pending is None and not bus.stores
            results.append((ok,after,tuple(bus.reads),mem[symbols['plan_read_count']&65535],seen));clocks.append(clock)
        assert results[0]==results[1],(cases,label,m,buffer,capacity,mutations,raw_change,to,foreground,commands,[(r[0],r[3:]) for r in results],next((i for i,(a,b) in enumerate(zip(*results)) if a!=b),None))
        if expected is not None:assert results[0][0]==expected,(label,'expected',expected,results[0][0])
        if no_spi:assert not results[0][2],(label,'unexpected SPI')
        if event:assert results[0][4],(label,'unobserved event')
        if label=='valid':
            field=results[0][1][PLAN-0x120:PLAN-0x120+13];command=int.from_bytes(images[m][31232+(20 if buffer else 17):31232+(22 if buffer else 19)],'little')
            assert field==packed(CMD)+packed(FG)+packed(command)+bytes((91,0,0,0,0,capacity-capacity%9,buffer))
        digest.update(repr((label,m,buffer,capacity,mutations,raw_change,to,foreground,commands,opened,owner,epoch,fail,event,results[0])).encode());costs.append((label,*clocks));counts[label]+=1;cases+=1
        if cases%128==0:print('PASS paired Init C/ASM',cases,label,flush=True)
    for m in range(14):
        for buffer in (0,1):
            for capacity in range(10,251,10):compare('valid',m,buffer,capacity,expected=1)
    for capacity in range(256):compare('capacity',capacity=capacity,expected=int(10<=capacity<=250 and capacity%10==0),no_spi=not(10<=capacity<=250 and capacity%10==0))
    for at in (CMD+42,CMD+43):
        for value in range(256):compare('command-status',mutations=((at,bytes((value,))),),expected=int(value==0 if at==CMD+42 else value in (0,2,3)),no_spi=not(value==0 if at==CMD+42 else value in (0,2,3)))
    for at in (CMD,PAIR,PAIR+2,CMD+2):compare('NULL-member',mutations=((at,b'\0\0'),),expected=0,no_spi=True)
    for name,args in (('to',dict(to=0)),('commands',dict(commands=0)),('foreground',dict(foreground=0))):compare('NULL-argument',**args,expected=0,no_spi=True)
    for buffer in (0,1,2,255):
        for owner in (0,1,2,255):compare('buffer-owner',buffer=buffer,owner=owner,expected=int(buffer<2 and owner<2 and buffer==(owner^1)),no_spi=not(buffer<2 and owner<2 and buffer==(owner^1)))
    for opened in (0,1,255):
        for valid in (0,1,255):
            for epoch in (90,91,92):compare('foreground-ready',opened=opened,epoch=epoch,mutations=((FG+5,bytes((valid,))),),expected=int(bool(opened and valid and epoch==91)),no_spi=not(opened and valid and epoch==91))
    for at,size in ((CMD,50),(PAIR,42),(RECORDS,16),(WORK,448),(BATCH,90),(FG,6)):
        for delta in (-13,-12,-1,0,1,size-1,size):
            overlap=-13<delta<size;compare('plan-alias-boundary',to=at+delta,expected=0 if overlap else None,no_spi=overlap)
    # Foreground can overlap unchecked pending/cache/record bytes without
    # corrupting initial scalar guards; these must be rejected BEFORE any IO.
    for at in (CMD+23,PAIR+20,RECORDS+4,WORK,WORK+447,BATCH,BATCH+89):
        fg=images[11][31232+23:31232+26]+bytes((0,91,1));compare('foreground-alias',foreground=at,mutations=((at,fg),),expected=0,no_spi=True)
    raw=images[11]
    for i in range(30):
        for bit in (1,128):compare('descriptor-byte',raw_change=(31232+i,bytes((raw[31232+i]^bit,))))
    for at,n in ((PAIR+20,4),(PAIR+28,4),(PAIR+12,4),(FG,4),(CMD+4,2),(CMD+6,2),(RECORDS+10,2),(RECORDS+13,1)):
        original=fixture(11)[at:at+n]
        for i in range(n):
            value=bytearray(original);value[i]^=128;compare('initialized-address-byte',mutations=((at,bytes(value)),),expected=0)
    compare('provider-failure',fail=1,expected=0)
    for byte in (1,15,30):
        for event in ('epoch','close','owner'):compare('payload-event',event=(byte,event),expected=int(event=='owner'))
    for path in (Path(__file__),ROOT/'src/NativeFightPlan.h',ROOT/'src/PunchOutNativeDirectCommands.h',ROOT/'src/PunchOutNativeSourcePair.h',ROOT/'src/PunchOutNativeSourceCache.h',ROOT/'src/PunchOutNativeDirectRecords.h',ROOT/'src/PunchOutNativeForegroundRows.h',ROOT/'src/PlayableNativeSourceCache.c',ROOT/'src/NativeFightStreamInit.c',ROOT/'tools/build_native_paired_renderer_avr.py',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/avr_tools.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR_kernel_SPI=True,exact_original_paired_Init=True,cases=cases,counts=dict(counts),maximum_stack_bytes=dict(maxstack),case_clocks=costs,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS paired Init',cases,'stack',dict(maxstack),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
