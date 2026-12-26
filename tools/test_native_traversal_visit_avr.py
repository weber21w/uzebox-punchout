#!/usr/bin/env python3
"""Execute full immutable field traversal, exact host oracle and SPI staging."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct

from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]
STATE,SOURCE,OAM,WORK,CONTEXT=0x640,0x680,0x900,0xa20,0x720


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    parser.add_argument('--colors',type=int,nargs='+',default=[0,1])
    parser.add_argument('--faults',action='store_true')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or digest==expected,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw

    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,digest in value['source_bindings'].items():bind(path,digest)
        return value

    build=report(args.prepared/'validation.json')
    host_folder=ROOT/'build/native-referee-fight-rows-host-v76';report(host_folder/'validation.json')
    fixtures=json.loads(bind(host_folder/'fixtures.json'))
    selected=[]
    for match in args.matches:
        candidates=[c for c in fixtures if c['match']==match and c['profile']=='pressure']
        if not candidates:candidates=[c for c in fixtures if c['match']==match]
        assert candidates,match
        for tired in args.colors:selected.append(dict(candidates[0],tired=tired))
    lib=C.CDLL(str(host_folder/'fight.so'));bind(host_folder/'fight.so')
    ptr=C.POINTER(C.c_ubyte)
    lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
    lib.produce.argtypes=[ptr,ptr,C.c_uint16,C.c_ubyte,ptr];lib.produce.restype=C.c_ubyte
    scalar_folder=ROOT/'build/native-foreground-delta-sequence-avr-v68'
    report(scalar_folder/'validation.json');scalar=C.CDLL(str(scalar_folder/'reference.so'))
    bind(scalar_folder/'reference.so')
    scalar.reference_init.argtypes=[ptr,C.c_ubyte];scalar.reference_init.restype=C.c_ubyte
    scalar.reference_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];scalar.reference_frame.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)

    program,symbols=load(args.prepared/'rows.elf');bind(args.prepared/'rows.elf')
    flash=bind(args.prepared/'rows.bin').ljust(65536,b'\0');assert len(flash)==65536
    data_start,data_end,bss_end=(symbols[name]&65535 for name in ('__data_start','__data_end','__bss_end'))
    rng=random.Random(0x4698701);positions=shadow_addresses();cases=[];maximum_stack=0;minimum_gap=999999
    mem=bus=None;clock=0;entry_stack={};callback_count=0

    def put(name,value):mem[symbols[name]&65535]=value

    def call(name,registers):
        nonlocal clock,maximum_stack,minimum_gap,callback_count
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(registers);final={}
        origin=clock
        def before(pc,cycle,registers,memory):
            nonlocal callback_count
            if pc==symbols['PO_FieldTest_Visitor']:callback_count+=1
        _,clocks,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,
            flash=flash,hardware_stack=True,max_steps=15000000,
            io_read=lambda at,cycle:bus.read(at,origin+cycle),
            io_write=lambda at,value,cycle:bus.write(at,value,origin+cycle),instruction_hook=before)
        clock+=clocks+32
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),name
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        allowed=set(range(0x20,0x60))|set(range(data_start,bss_end))|set(range(STATE,STATE+28))
        allowed|=set(range(SOURCE,SOURCE+8))|set(range(OAM,OAM+256))|set(range(WORK,WORK+448))
        allowed|=set(range(CONTEXT,CONTEXT+12))|set(range(0xf00,4352))
        assert set(writes)<=allowed and set(reads)<=allowed,(name,'bounds',set(writes)-allowed,set(reads)-allowed)
        assert bus.port&16 and bus.pending is None and bus.pending_store is None
        assert not mem[symbols['po_error']&65535]
        stack=[at for at in writes if at>=0xf00]
        maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        entry_stack[name]=max(entry_stack.get(name,0),4352-min(stack) if stack else 0)
        minimum_gap=min(minimum_gap,bus.minimum_read_gap)
        return final[24],clocks

    def reset(case,snapshot,image,foreground,fault=(0,0,0)):
        nonlocal mem,bus,clock
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
        if data_end>data_start:
            at=symbols['__data_load_start'];mem[data_start:data_end]=flash[at:at+data_end-data_start]
        put('po_epoch',77);put('po_native_prepare_open',1);put('po_opponent',case['match'])
        raw=bytearray(image);raw[7962:8173]=bytes(snapshot[at-8192] for at in positions)
        extra=31232
        pose=int.from_bytes(raw[extra+23:extra+26],'little')
        back=int.from_bytes(raw[extra+20:extra+23],'little')
        assert 0<=pose<=131072-448 and 65536<=back<=131072-1520
        stage=back+224
        assert stage+144*9==back+1520
        assert not(pose<back+1520 and back<pose+448)
        raw[pose:pose+432]=foreground;raw[stage:stage+1296]=b'\xa5'*1296
        mem[OAM:OAM+256]=snapshot[2048:2304]
        mem[SOURCE:SOURCE+8]=struct.pack('<H6B',OAM,80,case['height'],case['low_fe'],case['high_fe'],case['match'],case['bottom'])
        for at,n in ((STATE,28),(WORK,448),(CONTEXT,12)):
            mem[at-1:at+n+1]=b'\xa5'*(n+2)
        mem[CONTEXT:CONTEXT+12]=struct.pack('<IIBBBB',pose,stage,0,*fault)
        bus=CacheSPI(raw,mem);clock=0
        call('PO_TableReset',{})
        assert call('PO_NativeDirectMetadata_Init',{24:STATE&255,25:STATE>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
        ok,begin=call('PO_NativeFieldBatch_Begin',{24:WORK&255,25:WORK>>8,22:448&255,23:448>>8,
            20:OAM&255,21:OAM>>8,18:case['height'],16:case['top'],14:case['bottom']})
        assert ok
        return bytes(raw),stage,begin

    def visit(entry,case):
        visitor=symbols['PO_FieldTest_Visitor']//2
        return call(entry,{24:STATE&255,25:STATE>>8,22:SOURCE&255,23:SOURCE>>8,20:case['top'],18:case['tired'],
            16:WORK&255,17:WORK>>8,14:448&255,15:448>>8,
            12:visitor&255,13:visitor>>8,10:CONTEXT&255,11:CONTEXT>>8})

    for case in selected:
        match=case['match'];path=ROOT/'build/native-roster-display-v54'/case['snapshot_file']
        bind(path);snapshot=unpack(path)[case['snapshot']]
        image=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin')
        legacy=bind(ROOT/f'build/native-foreground-allocated-v62/fight-{match:02}.bin')
        assert scalar.reference_init(array(legacy),match)
        table=(C.c_ubyte*432)()
        assert scalar.reference_frame(array(snapshot[2048:2304]),case['height'],case['low_fe'],case['high_fe'],match,case['bottom'],table)
        foreground=bytes(table)
        assert lib.start(array(image),match,array(bytes(snapshot[at-8192] for at in positions)))
        expected=bytearray()
        for y in range(80,224):
            rid,x=struct.unpack_from('<HB',foreground,(y-80)*3)
            settings=bytes((y,case['height'],case['low_fe'],case['high_fe'],match,case['bottom'],case['top'],case['tired']))
            output=array(b'\xa5'*11)
            assert lib.produce(array(snapshot[2048:2304]),array(settings),rid,x,output),(match,y,'host coverage')
            row=bytes(output);assert row[2:4]==bytes(2)
            expected.extend(row[:2]+row[4:])
        metrics=[]
        for entry in ('PO_FieldReferenceVisit','PO_NativeFightRows_Visit'):
            original,stage,begin=reset(case,snapshot,image,foreground)
            oldsource=bytes(mem[SOURCE:SOURCE+8]);oldoam=bytes(mem[OAM:OAM+256])
            reads_before=len(bus.reads);callbacks_before=callback_count
            ok,clocks=visit(entry,case)
            assert ok and mem[CONTEXT+8]==144,(entry,match,'result',ok,mem[CONTEXT+8])
            assert callback_count-callbacks_before==288
            assert bytes(bus.image[stage:stage+1296])==expected,(entry,match,'staged semantic rows')
            allowed=set(range(stage,stage+1296));assert len(bus.stores)==1296
            assert {at for at,value in bus.stores}==allowed
            assert all(a==b for i,(a,b) in enumerate(zip(bus.image,original)) if i not in allowed)
            assert mem[SOURCE:SOURCE+8]==oldsource and mem[OAM:OAM+256]==oldoam
            for at,n in ((STATE,28),(WORK,448),(CONTEXT,12)):
                assert mem[at-1]==mem[at+n]==165
            metrics.append(dict(entry=entry,begin_clocks=begin,visit_clocks=clocks,
                SPI_payload_reads=len(bus.reads)-reads_before,SPI_payload_writes=len(bus.stores)))
        assert metrics[1]['visit_clocks']<metrics[0]['visit_clocks']
        wire=args.output/f'm{match:02}-t{case["tired"]}.rows';wire.write_bytes(expected);bind(wire)
        cases.append(dict(match=match,tired=case['tired'],snapshot_file=case['snapshot_file'],snapshot=case['snapshot'],
            rows=144,wire_sha256=hashlib.sha256(expected).hexdigest(),measurements=metrics))
        print('PASS field traversal',match,case['tired'],[m['visit_clocks'] for m in metrics],flush=True)
        (args.output/'progress.json').write_text(json.dumps(cases,indent=2)+'\n')

    faults=[]
    if args.faults:
        # The last case's full field is known to succeed. Abort at early,
        # middle and final callback boundaries; earlier staging is private.
        for y in (80,81,151,223):
            for phase in (0,1):
                for event in (1,2,3):
                    original,stage,begin=reset(case,snapshot,image,foreground,(y,phase,event))
                    ok,clocks=visit('PO_NativeFightRows_Visit',case)
                    assert not ok,(y,phase,event)
                    want=(y-80)+(phase==1 and event!=3)
                    assert mem[CONTEXT+8]==want,(y,phase,event,mem[CONTEXT+8],want)
                    assert len(bus.stores)==want*9
                    assert bus.image[stage:stage+want*9]==expected[:want*9]
                    assert bus.image[stage+want*9:stage+1296]==b'\xa5'*(1296-want*9)
                    faults.append(dict(y=y,phase=phase,event=event,completed_private_rows=want))
        print('PASS callback aborts',len(faults),flush=True)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py',
                 ROOT/'src/NativeFightTraversal.c',ROOT/'src/NativeFightTraversal.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=build['compiler'],fields=len(cases),matching_rows_per_path=len(cases)*144,
        checked_and_continuation_and_host_exact=True,real_SPI_foreground_reads_and_private_staging=True,
        new_static_SRAM_bytes=0,new_SPI_allocation_bytes=0,
        private_compact_row_bytes=9,private_stage_offset=224,private_stage_bytes=1296,
        maximum_stack_bytes=maximum_stack,entry_stack=entry_stack,minimum_SPI_read_gap=minimum_gap,
        callback_abort_cases=len(faults),faults=faults,cases=cases,
        full_native_frontend=False,field469_verified=False,whole_bout_pacing_verified=False,
        full_field_deadline_verified=False,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS traversal',len(cases),'fields;',len(faults),'callback aborts; stack',maximum_stack,flush=True)


if __name__=='__main__':main()
