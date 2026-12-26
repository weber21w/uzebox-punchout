#!/usr/bin/env python3
"""Execute completed-field transactions with real AVR/kernel SPI and owner faults."""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
ROOT=Path(__file__).resolve().parents[1]
STATE,CFG,OAM,WORK,FIELD=0x200,0x240,0x280,0x400,0x600

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    host=json.loads(bind(ROOT/'build/native-field-reuse-protocol-v106/validation.json'));assert host['passed']
    for path,h in host['source_bindings'].items():bind(path,h)
    alloc=json.loads(bind(ROOT/'build/native-field-reuse-allocated-v106/validation.json'));assert alloc['passed']
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    fixture=out/'io.c';fixture.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_native_prepare_open,po_native_source_front;
volatile u16 field_test_io_count,field_test_fail_at;
u8 PO_NativeSourcePair_Front(void){return po_native_source_front;}
#define PO_NativeSourceCache_Read field_test_raw_read
#define PO_NativeSourceCache_Write field_test_raw_write
#include "PlayableNativeSourceCache.c"
#undef PO_NativeSourceCache_Read
#undef PO_NativeSourceCache_Write
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){u8 ok=field_test_raw_read(at,to,n);++field_test_io_count;return field_test_io_count==field_test_fail_at?0:ok;}
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){u8 ok=field_test_raw_write(at,from,n);++field_test_io_count;return field_test_io_count==field_test_fail_at?0:ok;}
''');bind(fixture)
    sources=[ROOT/'src/NativeFieldReuseReference.c',fixture,ROOT/'src/NativeSourceWrite22.s',ROOT/'kernel/spiram.s']
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DSPIRAM_RELAX_GUARD=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];compat=[];objects=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        h=out/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    for source in sources:
        bind(source);obj=out/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
    elf=out/'field.elf';binary=out/'field.bin';roots='-Wl,--gc-sections,--relax,-e,PO_NativeFieldReuseReference_Init'+''.join(',-u,PO_NativeFieldReuseReference_'+n for n in ('Probe','Prepare','Commit'))
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-mcall-prologues','-flto','-nostdlib',roots,*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf)
    rng=random.Random(0x46910601);mem=bus=None;clock=0;fault=None;seen=False;maxstack=0;calls=0
    def put(n,v,size=1):mem[symbols[n]&65535:(symbols[n]&65535)+size]=v.to_bytes(size,'little')
    def value(n,size=1):return int.from_bytes(mem[symbols[n]&65535:(symbols[n]&65535)+size],'little')
    def restore(memory,image):
        nonlocal mem,bus,clock
        mem=bytearray(memory);bus=CacheSPI(bytearray(image),mem);clock=0
    def call(name,args):
        nonlocal clock,seen,maxstack,calls
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={};origin=clock
        def inject(kind):
            nonlocal seen
            if fault and not seen and fault[0]==kind and (len(bus.reads) if kind=='read' else len(bus.stores))>=fault[1]:
                seen=True
                if fault[2]=='epoch':put('po_epoch',(value('po_epoch')+1)&255)
                elif fault[2]=='owner':put('po_native_source_front',value('po_native_source_front')^1)
                else:put('po_native_prepare_open',0)
        def read(at,t):
            result=bus.read(at,origin+t)
            if at==0x4e:inject('read')
            return result
        def write(at,v,t):bus.write(at,v,origin+t);inject('write')
        before_cfg=bytes(mem[CFG:CFG+32]);before_oam=bytes(mem[OAM:OAM+256]);before_field=bytes(mem[FIELD:FIELD+4]);edges=bytes((mem[WORK-1],mem[WORK+448],mem[FIELD-1],mem[FIELD+4]))
        _,cost,_,writes,reads=run(program,symbols['PO_NativeFieldReuseReference_'+name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=3000000,io_read=read,io_write=write)
        clock+=cost+32;calls+=1
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        assert mem[CFG:CFG+32]==before_cfg and mem[OAM:OAM+256]==before_oam and bytes((mem[WORK-1],mem[WORK+448],mem[FIELD-1],mem[FIELD+4]))==edges
        if name!='Probe' or final[24]!=2:assert mem[FIELD:FIELD+4]==before_field
        ds,de=(symbols[n]&65535 for n in ('__data_start','__bss_end'))
        writable=set(range(0x20,0x60))|set(range(ds,de))|set(range(STATE,STATE+12))|set(range(WORK,WORK+448))|set(range(FIELD,FIELD+4))|set(range(0xf00,4352))
        assert set(writes)<=writable and set(reads)<=(writable|set(range(CFG,CFG+32))|set(range(OAM,OAM+256))),(name,'bounds')
        stack=[at for at in writes if at>=0xf00];maxstack=max(maxstack,4352-min(stack) if stack else 0)
        assert bus.port&16 and bus.pending is None and bus.pending_store is None
        return final[24],cost
    def probe():return call('Probe',{24:STATE&255,25:STATE>>8,22:CFG&255,23:CFG>>8,20:OAM&255,21:OAM>>8,18:WORK&255,19:WORK>>8,16:FIELD&255,17:FIELD>>8})
    def prepare():return call('Prepare',{24:STATE&255,25:STATE>>8,22:CFG&255,23:CFG>>8,20:OAM&255,21:OAM>>8,18:WORK&255,19:WORK>>8})
    def commit():return call('Commit',{24:STATE&255,25:STATE>>8,22:CFG&255,23:CFG>>8,20:FIELD&255,21:FIELD>>8,18:WORK&255,19:WORK>>8})
    digest=hashlib.sha256();cases=[];seed=None
    for item in alloc['cases']:
        match=item['match'];raw=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{match:02}.bin',item['sha256']);layout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{match:02}.json'))
        initial=bytearray(65536);initial[0x5d:0x5f]=(4351).to_bytes(2,'little');initial[0x22]=0xb5
        ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));initial[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        restore(initial,raw);put('po_epoch',77);put('po_native_prepare_open',1);put('po_native_source_front',1)
        mem[WORK-1:WORK+449]=b'\xa5'*450;mem[FIELD-1:FIELD+5]=b'\xa5'*6;mem[OAM:OAM+256]=bytes((255,0,0,0))*64
        assert call('Init',{24:STATE&255,25:STATE>>8,22:match,20:7,21:0})[0]
        rows=int.from_bytes(raw[31258:31260],'little');pair=layout['native_source_pair']
        for buffer in (0,1):
            cfg=bytearray((match,8,29,1,176,176,0,7,0,buffer,48,buffer));command=layout['fixed_addresses']['command_back' if buffer else 'command_front'];cfg+=(command&65535).to_bytes(2,'little')
            for at in (pair['pixels'][buffer],pair['tags'][buffer],pair['dirty'][buffer]):cfg+=at.to_bytes(3,'little')
            cfg+=struct.pack('<HHH',rows,0,100)+(31232+288).to_bytes(3,'little');mem[CFG:CFG+32]=cfg;put('po_native_source_front',buffer^1)
            assert probe()[0]==1;ok,prep=prepare();assert ok
            ta=pair['tags'][buffer];bus.image[ta:ta+288]=b''.join(((i*13)%rows).to_bytes(2,'little') for i in range(144));bus.image[pair['dirty'][buffer]]=0
            bus.image[command:command+1520]=bytes((i*7+buffer)&255 for i in range(1520));field=struct.pack('<HBB',command&65535,21,128 if buffer else 0);mem[FIELD:FIELD+4]=field
            ok,comm=commit();assert ok;mem[FIELD:FIELD+4]=b'\xa5'*4;before=len(bus.stores);ok,hit=probe();assert ok==2 and mem[FIELD:FIELD+4]==field and len(bus.stores)==before
            cases.append(dict(match=match,buffer=buffer,Prepare_clocks=prep,Commit_clocks=comm,Probe_hit_clocks=hit))
        base=item['address'];digest.update(bytes(bus.image[base:base+1664]))
        if match==11:seed=(bytes(mem),bytes(bus.image),bytes(cfg),field)
        print('PASS field reuse real SPI',match,'hit',cases[-2]['Probe_hit_clocks'],hit,flush=True)
    assert digest.hexdigest()==host['result_sha256']
    memory,image,cfg,field=seed;fault_cases=[]
    def reset():
        restore(memory,image);put('po_epoch',91);put('po_native_prepare_open',1);put('po_native_source_front',cfg[9]^1);mem[FIELD:FIELD+4]=b'\xa5'*4
    def recover():
        put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',cfg[9]^1);put('field_test_fail_at',0,2)
        assert probe()[0]==1 and prepare()[0];mem[FIELD:FIELD+4]=field;assert commit()[0] and probe()[0]==2
    for operation,steps in (('Probe',host['Probe_transfers']),('PrepareCommit',host['PrepareCommit_transfers'])):
        for at in range(1,steps+1):
            reset();put('field_test_io_count',0,2);put('field_test_fail_at',at,2)
            ok=probe()[0]==2 if operation=='Probe' else bool(prepare()[0] and (mem.__setitem__(slice(FIELD,FIELD+4),field) is None) and commit()[0])
            assert not ok and mem[STATE+8]==2 and mem[STATE+9]==0,(operation,at)
            recover();fault_cases.append(dict(operation=operation,kind='provider',at=at))
    for operation in ('Probe','Prepare','Commit'):
        for kind in (('read',) if operation=='Probe' else ('read','write')):
            for event in ('epoch','close','owner'):
                reset()
                if operation=='Commit':assert prepare()[0];mem[FIELD:FIELD+4]=field
                bus.reads.clear();bus.stores.clear();fault=(kind,1,event);seen=False
                ok={'Probe':probe,'Prepare':prepare,'Commit':commit}[operation]()[0]
                assert not ok and seen and mem[STATE+8]==3 and mem[STATE+9]==0,(operation,kind,event)
                fault=None;recover();fault_cases.append(dict(operation=operation,kind=kind,event=event))
    for path in (Path(__file__),ROOT/'src/NativeFieldReuse.h',ROOT/'src/PlayableNativeSourceCache.c',ROOT/'tools/avr_tools.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,ship_eligible=False,protocol_is_C_reference=True,actual_AVR_and_kernel_SPI=True,source_owner_faults_executed=True,paired_renderer_reuse_integrated=False,
        all14_two_buffer_payloads_equal_host_model=True,Probe_all_hits_below_124440=all(c['Probe_hit_clocks']<124440 for c in cases),maximum_stack_bytes=maxstack,calls=calls,cases=cases,transfer_faults=fault_cases,
        result_sha256=digest.hexdigest(),source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS field reuse real SPI',len(cases),'hits',len(fault_cases),'faults stack',maxstack,flush=True)
if __name__=='__main__':main()
