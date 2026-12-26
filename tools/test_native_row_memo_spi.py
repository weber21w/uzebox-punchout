#!/usr/bin/env python3
"""Execute the portable protocol plus ASM masks on AVR and real kernel SPI.

Compare all14 cold/warm memo payloads with the host transaction oracle.
This remains a component reference, not an integrated renderer/ASM protocol.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
ROOT=Path(__file__).resolve().parents[1]
STATE,CFG,OAM,WORK,ROW=0x200,0x240,0x280,0x400,0x600


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    host=json.loads(bind(ROOT/'build/native-row-memo-protocol-v104/validation.json'));assert host['passed']
    for path,h in host['source_bindings'].items():bind(path,h)
    allocation=json.loads(bind(ROOT/'build/native-row-memo-allocated-v104/validation.json'));assert allocation['passed']
    stub=a.output/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    fixture=a.output/'provider.c';fixture.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_native_prepare_open;
volatile u16 memo_test_io_count,memo_test_fail_at;
#define PO_NativeSourceCache_Read memo_test_raw_read
#define PO_NativeSourceCache_Write memo_test_raw_write
#include "PlayableNativeSourceCache.c"
#undef PO_NativeSourceCache_Read
#undef PO_NativeSourceCache_Write
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){u8 ok=memo_test_raw_read(at,to,n);++memo_test_io_count;return memo_test_io_count==memo_test_fail_at?0:ok;}
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){u8 ok=memo_test_raw_write(at,from,n);++memo_test_io_count;return memo_test_io_count==memo_test_fail_at?0:ok;}
''');bind(fixture)
    sources=[ROOT/'src/NativeRowMemoProtocolReference.c',ROOT/'src/NativeRowMemoDirty.s',ROOT/'src/NativeSourceWrite22.s',ROOT/'kernel/spiram.s',fixture]
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-DSPIRAM_RELAX_GUARD=1','-I'+str(a.output),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        h=a.output/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    objects=[]
    for source in sources:
        bind(source);obj=a.output/(source.stem+'.o');subprocess.run([tool('avr-gcc'),*flags,*(['-x','assembler-with-cpp'] if source.suffix=='.s' else compat),'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
    roots='-Wl,--gc-sections,--relax,-e,PO_NativeRowMemoReference_Init'+''.join(',-u,PO_NativeRowMemoReference_'+n for n in ('Begin','Load','Store','Commit'))
    elf=a.output/'memo.elf';binary=a.output/'memo.bin';subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',roots,*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True);subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf)
    rng=random.Random(0x46910402);mem=bus=None;fault=None;fault_seen=False;maxstack=0;calls=0;clock=0;cpu_clock=0;costs={}
    def put(name,value,n=1):mem[symbols[name]&65535:(symbols[name]&65535)+n]=value.to_bytes(n,'little')
    def value(name,n=1):return int.from_bytes(mem[symbols[name]&65535:(symbols[name]&65535)+n],'little')
    def restore(memory,image):
        nonlocal mem,bus,clock,cpu_clock
        mem=bytearray(memory);bus=CacheSPI(bytearray(image),mem);clock=0;cpu_clock=0
    def call(name,args):
        nonlocal maxstack,calls,clock,fault_seen,cpu_clock
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={};origin=clock
        def inject(kind):
            nonlocal fault_seen
            if fault and not fault_seen and fault[0]==kind:
                count=len(bus.reads) if kind=='read' else len(bus.stores)
                if count>=fault[1]:
                    fault_seen=True
                    if fault[2]=='epoch':put('po_epoch',(value('po_epoch')+1)&255)
                    else:put('po_native_prepare_open',0)
        def read(at,t):
            result=bus.read(at,origin+t)
            if at==0x4e:inject('read')
            return result
        def write(at,v,t):bus.write(at,v,origin+t);inject('write')
        before_row=bytes(mem[ROW:ROW+11]);before_cfg=bytes(mem[CFG:CFG+9]);before_oam=bytes(mem[OAM:OAM+256]);before_work_edges=bytes((mem[WORK-1],mem[WORK+448]));before_row_edges=bytes((mem[ROW-1],mem[ROW+11]))
        _,cost,_,writes,reads=run(program,symbols['PO_NativeRowMemoReference_'+name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=3000000,io_read=read,io_write=write)
        clock+=cost+32;cpu_clock+=cost;costs[name]=costs.get(name,0)+cost;calls+=1
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),name
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little') and bus.port&16 and bus.pending is None and bus.pending_store is None
        assert mem[CFG:CFG+9]==before_cfg and mem[OAM:OAM+256]==before_oam and bytes((mem[WORK-1],mem[WORK+448]))==before_work_edges and bytes((mem[ROW-1],mem[ROW+11]))==before_row_edges
        start,bss=(symbols[n]&65535 for n in ('__data_start','__bss_end'))
        writable=set(range(0x20,0x60))|set(range(start,bss))|set(range(STATE,STATE+32))|set(range(WORK,WORK+448))|set(range(ROW,ROW+11))|set(range(0xf00,4352))
        readable=writable|set(range(CFG,CFG+9))|set(range(OAM,OAM+256))
        assert set(writes)<=writable and set(reads)<=readable,(name,'bounds',set(writes)-writable,set(reads)-readable)
        use=[at for at in writes if at>=0xf00];maxstack=max(maxstack,4352-min(use) if use else 0)
        if name=='Store':assert mem[ROW:ROW+11]==before_row
        return final[24],cost
    def recipe(i,rows):return struct.pack('<IHHBBB',(i*17)%rows,100+i%200,300+i,16+i%128,(88+i)&255,88)
    def begin():return call('Begin',{24:STATE&255,25:STATE>>8,22:CFG&255,23:CFG>>8,20:OAM&255,21:OAM>>8,18:WORK&255,19:WORK>>8})[0]
    def row_call(kind,y):return call(kind,{24:STATE&255,25:STATE>>8,22:y,20:0,18:176,16:ROW&255,17:ROW>>8})[0]
    def field(rows,expected_hit):
        assert begin();hits=0
        for i in range(144):
            mem[ROW:ROW+11]=b'\xa5'*11;status=row_call('Load',i+80);assert status==expected_hit,(i,status)
            if status==2:assert mem[ROW:ROW+11]==recipe(i,rows);hits+=1
            else:
                assert mem[ROW:ROW+11]==b'\xa5'*11;mem[ROW:ROW+11]=recipe(i,rows);assert row_call('Store',i+80)
        assert call('Commit',{24:STATE&255,25:STATE>>8})[0];return hits
    digest=hashlib.sha256();cases=[];seed=None
    for item in allocation['cases']:
        match=item['match'];raw=bind(ROOT/f'build/native-row-memo-allocated-v104/fight-{match:02}.bin',item['sha256']);initial=bytearray(65536);initial[0x5d:0x5f]=(4351).to_bytes(2,'little');initial[0x22]=0xb5
        start,end=(symbols[n]&65535 for n in ('__data_start','__data_end'))
        initial[start:end]=flash[symbols['__data_load_start']:symbols['__data_load_start']+end-start]
        restore(initial,raw);put('po_epoch',77);put('po_native_prepare_open',1)
        mem[WORK-1:WORK+449]=b'\xa5'*450;mem[ROW-1:ROW+12]=b'\xa5'*13;mem[CFG:CFG+9]=bytes((match,8,29,1,176,176,0,7,0));mem[OAM:OAM+256]=bytes((255,0,0,0))*64
        rows=int.from_bytes(raw[31258:31260],'little')
        assert call('Init',{24:STATE&255,25:STATE>>8,22:match,20:7,21:0,18:rows&255,19:rows>>8})[0]
        cold_at=cpu_clock;costs.clear();assert field(rows,1)==0;cold=cpu_clock-cold_at;cold_costs=dict(costs)
        put('po_epoch',78);warm_at=cpu_clock;costs.clear();assert field(rows,2)==144;warm=cpu_clock-warm_at;warm_costs=dict(costs)
        base=item['address'];digest.update(bytes(bus.image[base:base+2240]))
        assert all(a==b for at,(a,b) in enumerate(zip(raw,bus.image)) if not base<=at<base+2240)
        cases.append(dict(match=match,cold_clocks=cold,warm_clocks=warm,cold_profile=cold_costs,warm_profile=warm_costs,transfers=len(bus.reads)+len(bus.stores)))
        if match==11:seed=(bytes(mem),bytes(bus.image),base,rows)
        print('PASS AVR memo protocol',match,'cold',cold,'warm',warm,flush=True)
    assert digest.hexdigest()==host['result_sha256']
    memory,image,base,rows=seed;fault_cases=[]
    for kind in ('read','write'):
        for event in ('epoch','close'):
            restore(memory,image);put('po_epoch',91);fault=(kind,1,event);fault_seen=False
            assert not begin() and fault_seen and mem[STATE+11]==0 and mem[STATE+10]==3
            fault=None;put('po_native_prepare_open',1);put('po_epoch',92)
            assert begin() and mem[STATE+12]==0 and mem[STATE+14:STATE+32]==b'\xff'*18
            fault_cases.append(dict(phase='Begin',kind=kind,event=event))
    restore(memory,image);put('po_epoch',91);put('memo_test_io_count',0,2);put('memo_test_fail_at',1,2)
    assert not begin() and mem[STATE+10]==2 and mem[STATE+11]==0
    fault_cases.append(dict(phase='Begin',kind='provider-return',event='IO'))
    for event in ('epoch','close'):
        restore(memory,image);put('po_epoch',91);assert begin();bus.reads.clear();bus.stores.clear();fault=('read',6,event);fault_seen=False;mem[ROW:ROW+11]=b'\xa5'*11
        assert not row_call('Load',80) and fault_seen and mem[ROW:ROW+11]==b'\xa5'*11 and mem[STATE+10]==3
        fault=None;fault_cases.append(dict(phase='Load',kind='read',event=event))
        restore(memory,image);put('po_epoch',91);assert begin();bus.reads.clear();bus.stores.clear();fault=('write',6,event);fault_seen=False;mem[ROW:ROW+11]=recipe(0,rows)
        assert not row_call('Store',80) and fault_seen and mem[STATE+10]==3 and bus.image[base+4]==0
        fault=None;fault_cases.append(dict(phase='Store',kind='write',event=event))
    for event in ('epoch','close'):
        restore(memory,image);put('po_epoch',91);assert begin()
        for i in range(144):mem[ROW:ROW+11]=b'\xa5'*11;assert row_call('Load',i+80)==2
        bus.reads.clear();bus.stores.clear();fault=('write',1,event);fault_seen=False
        assert not call('Commit',{24:STATE&255,25:STATE>>8})[0] and fault_seen and mem[STATE+10]==3
        fault=None;fault_cases.append(dict(phase='Commit',kind='write',event=event))
    for path in (Path(__file__),ROOT/'src/NativeRowMemo.h',ROOT/'src/NativeRowMemoProtocol.h',ROOT/'src/PlayableNativeSourceCache.c',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py',ROOT/'tools/avr_tools.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,protocol_is_C_reference=True,intercall_padding_included=False,timing_gate_proved=False,ASM_dirty_helpers_executed=True,actual_AVR_and_kernel_SPI=True,
        real_IRQ_exclusion_proved=False,production_row_cache_implemented=False,current_source_pinning_proved=False,
        all14_memo_payloads_equal_host_model=True,maximum_stack_bytes=maxstack,calls=calls,cases=cases,transfer_faults=fault_cases,
        ABI_SP_r1_and_memory_guards=True,minimum_SPI_write_gap=bus.minimum_write_gap,
        result_sha256=digest.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS real AVR memo protocol',len(cases),'images',len(fault_cases),'faults stack',maxstack,flush=True)

if __name__=='__main__':main()
