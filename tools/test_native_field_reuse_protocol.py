#!/usr/bin/env python3
"""Host transaction/partial-IO model for exact complete-field source leases."""
import argparse,ctypes as C,hashlib,json,struct,subprocess
from pathlib import Path
from avr_tools import host_compiler
ROOT=Path(__file__).resolve().parents[1]
class State(C.Structure):
    _fields_=[('base',C.c_uint32),('generation',C.c_uint16),('match',C.c_ubyte),('epoch',C.c_ubyte),('error',C.c_ubyte),('phase',C.c_ubyte),('owner',C.c_ubyte),('buffer',C.c_ubyte)]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    allocation=json.loads(bind(ROOT/'build/native-field-reuse-allocated-v106/validation.json'));assert allocation['passed']
    for path,h in allocation['source_bindings'].items():bind(path,h)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;\n');bind(stub)
    fixture=out/'provider.c';fixture.write_text('''#include <assert.h>
#include <string.h>
#include "NativeFieldReuse.h"
u8 field_test_image[131072],field_test_epoch=77,field_test_open=1,field_test_owner=1,field_test_mode;
u32 field_test_calls,field_test_fault_at,field_test_partial,field_test_faults,field_test_base;
u8 PO_NativeSourceCache_IsOpen(void){return field_test_open;}
u8 PO_NativeSourceCache_Epoch(void){return field_test_epoch;}
u8 PO_NativeSourcePair_Front(void){return field_test_owner;}
static u8 transfer(u32 at,u8 *to,const u8 *from,u8 n){
 assert(n && at<131072UL && at+n<=131072UL && (u32)(u16)at+n<=65536UL);
 if(from)assert(at>=field_test_base && at+n<=field_test_base+1664);
 u8 fault=field_test_mode && ++field_test_calls==field_test_fault_at;
 if(!field_test_mode)++field_test_calls;
 u8 count=fault?(field_test_partial<n?field_test_partial:n):n;
 if(from)memcpy(field_test_image+at,from,count);else memcpy(to,field_test_image+at,count);
 if(fault){++field_test_faults;if(field_test_mode==2)++field_test_epoch;if(field_test_mode==3)field_test_open=0;if(field_test_mode==4)field_test_owner^=1;return field_test_mode!=1;}
 return 1;
}
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){return transfer(at,to,0,n);}
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){return transfer(at,0,from,n);}
''');bind(fixture)
    sources=[ROOT/'src/NativeFieldReuseReference.c',fixture]
    for path in [*sources,ROOT/'src/NativeFieldReuse.h']:bind(path)
    library=out/'protocol.so';subprocess.run([host_compiler(),'-O2','-shared','-fPIC','-I'+str(out),'-I'+str(ROOT/'src'),*map(str,sources),'-o',str(library)],check=True);bind(library)
    lib=C.CDLL(str(library));assert C.sizeof(State)==12
    image=(C.c_ubyte*131072).in_dll(lib,'field_test_image');ctl={n:C.c_uint32.in_dll(lib,'field_test_'+n) for n in ('calls','fault_at','partial','faults','base')}
    byte={n:C.c_ubyte.in_dll(lib,'field_test_'+n) for n in ('epoch','open','owner','mode')}
    fn={n:getattr(lib,'PO_NativeFieldReuseReference_'+n) for n in ('Init','Probe','Prepare','Commit')}
    fn['Init'].argtypes=[C.POINTER(State),C.c_ubyte,C.c_uint16]
    fn['Probe'].argtypes=[C.POINTER(State),*([C.c_void_p]*4)]
    fn['Prepare'].argtypes=[C.POINTER(State),*([C.c_void_p]*3)]
    fn['Commit'].argtypes=[C.POINTER(State),*([C.c_void_p]*3)]
    for f in fn.values():f.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    work=(C.c_ubyte*450)();wp=C.cast(C.byref(work,1),C.c_void_p);output=(C.c_ubyte*6)();op=C.cast(C.byref(output,1),C.c_void_p)
    oam=bytes((255,0,0,0))*64;s=State();digest=hashlib.sha256();cases=[];seed=None
    def reset(cfg):
        byte['epoch'].value=77;byte['open'].value=1;byte['owner'].value=cfg[9]^1;byte['mode'].value=0
        for n in ('calls','fault_at','partial','faults'):ctl[n].value=0
    def probe(cfg,oo=oam):
        output[:]=b'\xa5'*6;work[:]=b'\xa5'*450
        status=fn['Probe'](C.byref(s),array(cfg),array(oo),wp,op)
        assert work[0]==work[-1]==165 and output[0]==output[-1]==165
        if status!=2:assert bytes(output)==b'\xa5'*6
        return status
    def prepare(cfg,oo=oam):
        work[:]=b'\xa5'*450;status=fn['Prepare'](C.byref(s),array(cfg),array(oo),wp)
        assert work[0]==work[-1]==165
        if status:assert image[s.base+cfg[9]*832+4]==0
        return status
    def commit(cfg,field):
        data=array(field);status=fn['Commit'](C.byref(s),array(cfg),data,wp)
        assert bytes(data)==field and work[0]==work[-1]==165;return status
    for c in allocation['cases']:
        match=c['match'];raw=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{match:02}.bin',c['sha256']);layout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{match:02}.json'))
        image[:]=raw;ctl['base'].value=c['address'];byte['owner'].value=1;byte['open'].value=1;byte['mode'].value=0;byte['epoch'].value=77
        assert fn['Init'](C.byref(s),match,7);rows=int.from_bytes(raw[31258:31260],'little');pair=layout['native_source_pair']
        for buffer in (0,1):
            cfg=bytearray((match,8,29,1,176,176,0,7,0,buffer,48,buffer));command=layout['fixed_addresses']['command_back' if buffer else 'command_front'];cfg+=(command&65535).to_bytes(2,'little')
            for at in (pair['pixels'][buffer],pair['tags'][buffer],pair['dirty'][buffer]):cfg+=at.to_bytes(3,'little')
            cfg+=struct.pack('<HHH',rows,0,100)+(31232+288).to_bytes(3,'little');assert len(cfg)==32;cfg=bytes(cfg);reset(cfg)
            assert probe(cfg)==1 and prepare(cfg)
            field=struct.pack('<HBB',command&65535,21,128 if buffer else 0)
            # Simulate a successful producer using only this back buffer. The
            # real paired renderer is tested separately; no raster claim here.
            ta=pair['tags'][buffer];image[ta:ta+288]=b''.join(((i*13)%rows).to_bytes(2,'little') for i in range(144));image[pair['dirty'][buffer]]=0
            image[command:command+1520]=bytes((i*7+buffer)&255 for i in range(1520))
            assert commit(cfg,field) and probe(cfg)==2 and bytes(output[1:5])==field
            cases.append(dict(match=match,buffer=buffer,Probe_transfers=ctl['calls'].value))
        digest.update(bytes(image[s.base:s.base+1664]))
        if match==11:seed=(bytes(image),bytes(s),cfg,field)
    baseline,state,cfg,field=seed;ctl['base'].value=State.from_buffer_copy(state).base;base=ctl['base'].value+cfg[9]*832
    def restore():
        nonlocal s
        image[:]=baseline;s=State.from_buffer_copy(state);reset(cfg)
    restore();assert probe(cfg)==2;probe_steps=ctl['calls'].value
    restore();assert prepare(cfg) and commit(cfg,field);stage_steps=ctl['calls'].value
    faults=0
    for operation,steps in (('Probe',probe_steps),('PrepareCommit',stage_steps)):
        for kind in (1,2,3,4):
            for at in range(1,steps+1):
                for partial in (0,6,255):
                    restore();byte['mode'].value=kind;ctl['fault_at'].value=at;ctl['partial'].value=partial
                    ok=probe(cfg)==2 if operation=='Probe' else bool(prepare(cfg) and commit(cfg,field))
                    assert not ok and ctl['faults'].value==1 and s.phase==0 and s.error,(operation,kind,at,partial)
                    reset(cfg);assert probe(cfg)==1
                    assert prepare(cfg) and commit(cfg,field) and probe(cfg)==2
                    faults+=1
    corruptions=0
    # Every persisted input byte and lease byte must prevent a hit when
    # changed alone, whether it is an ordinary MISS or a format rejection.
    for offset in [*range(5,504),*range(504,512),*range(512,802),0,1,2,3,4]:
        restore();image[base+offset]^=128;assert probe(cfg)!=2;corruptions+=1
    for i in range(256):
        restore();oo=bytearray(oam);oo[i]^=128;status=probe(cfg,oo);assert status==1,(i,status,s.error)
    for i in range(211):
        restore();image[7962+i]^=128;assert probe(cfg)==1
    ta=int.from_bytes(cfg[17:20],'little')
    for i in range(288):
        restore();image[ta+i]^=1;assert probe(cfg)!=2
    for dirty in (1,2,255):
        restore();image[int.from_bytes(cfg[20:23],'little')]=dirty;assert probe(cfg)!=2
    for i in range(24):
        restore();image[130464+i]^=1;before=bytes(s);assert not fn['Init'](C.byref(s),11,7) and bytes(s)==before
    restore();assert not commit(cfg,field)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in bindings.items())
    bind(Path(__file__));bind(ROOT/'tools/avr_tools.py')
    report=dict(passed=True,component_only=True,ship_eligible=False,portable_transaction_specification=True,actual_AVR_execution=False,actual_kernel_SPI=False,production_selected=False,
        state_bytes=12,work_bytes=448,images=14,buffers=2,cold_and_hit_pairs=28,Probe_transfers=probe_steps,PrepareCommit_transfers=stage_steps,
        partial_IO_epoch_close_owner_cases=faults,persisted_corruptions_prevented_hits=corruptions,changed_OAM_bytes=256,changed_shadow_bytes=211,changed_lease_bytes=288,directory_corruptions=24,
        paired_renderer_integration_verified=False,completed_field_reuse_lifetime_proved_only_under_owned_writer_contract=True,result_sha256=digest.hexdigest(),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS completed-field transaction', {k:v for k,v in report.items() if k not in ('cases','source_bindings')},flush=True)
if __name__=='__main__':main()
