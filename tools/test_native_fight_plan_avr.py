#!/usr/bin/env python3
"""Join real staging/compact consumption with C reference command generation."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct

from capture_native_display import unpack
from build_native_tile_storage import shadow_addresses
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]
READER,SOURCE,RECORDS,CACHE,ROW=0x640,0x680,0x6c0,0x6e0,0x700
COMMANDS,PLAN,FOREGROUND,FIELD,BATCH,OAM,WORK=0x740,0x780,0x7a0,0x7c0,0x800,0x900,0xa20


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    parser.add_argument('--colors',type=int,nargs='+',default=[0,1])
    parser.add_argument('--capacity',type=int,default=90);parser.add_argument('--faults',action='store_true')
    parser.add_argument('--referee',action='store_true')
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
    prior=report(ROOT/'build/native-traversal-fields-avr-v87/validation.json')
    selected=[case for case in prior['cases'] if case['match'] in args.matches and case['tired'] in args.colors]
    if args.referee:
        reference=report(ROOT/'build/native-traversal-referee-avr-v87/validation.json')
        selected=reference['cases']
    seen=set();selected=[case for case in selected if not(
        (case['match'],case['snapshot_file'],case['snapshot'],case['tired']) in seen or
        seen.add((case['match'],case['snapshot_file'],case['snapshot'],case['tired'])))]
    host_path=ROOT/'build/native-referee-fight-rows-host-v76/fight.so';bind(host_path)
    host=C.CDLL(str(host_path));ptr=C.POINTER(C.c_ubyte)
    host.start.argtypes=[ptr,C.c_ubyte,ptr];host.start.restype=C.c_ubyte
    host.foreground_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];host.foreground_frame.restype=C.c_ubyte
    host.produce.argtypes=[ptr,ptr,C.c_uint16,C.c_ubyte,ptr];host.produce.restype=C.c_ubyte
    scalar_path=ROOT/'build/native-foreground-delta-sequence-avr-v68/reference.so';bind(scalar_path)
    scalar=C.CDLL(str(scalar_path));ptr=C.POINTER(C.c_ubyte)
    scalar.reference_init.argtypes=[ptr,C.c_ubyte];scalar.reference_init.restype=C.c_ubyte
    scalar.reference_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];scalar.reference_frame.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    fixtures=json.loads(bind(ROOT/'build/native-referee-fight-rows-host-v76/fixtures.json'))
    if args.referee:fixtures+=json.loads(bind(ROOT/'build/native-referee-all-displays-host-v76/fixtures.json'))
    program,symbols=load(args.prepared/'rows.elf');bind(args.prepared/'rows.elf')
    flash=bind(args.prepared/'rows.bin').ljust(65536,b'\0');assert len(flash)==65536
    assert 'PO_NativeDirectCommands_Publish' not in symbols
    start,end,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
    rng=random.Random(0x4698801);positions=shadow_addresses();mem=bus=None;clock=0;maximum_stack=0;calls={}
    fault=None;fault_seen=False;field_cases=[];fault_cases=[]
    spans=((READER,28),(SOURCE,8),(RECORDS,16),(CACHE,20),(ROW,11),(COMMANDS,50),
           (PLAN,13),(FOREGROUND,6),(FIELD,4),(BATCH,250),(OAM,256),(WORK,448))
    def put(name,value):mem[symbols[name]&65535]=value
    def call(name,registers):
        nonlocal clock,maximum_stack,fault_seen
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(registers);final={};origin=clock
        def inject(kind,at):
            nonlocal fault_seen
            if fault and not fault_seen and kind==fault[0] and fault[1]<=at<fault[2]:
                fault_seen=True
                if fault[3]=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
                else:put('po_native_prepare_open',0)
        read_count=len(bus.reads);write_count=len(bus.stores)
        def read(at,cycle):
            nonlocal read_count
            value=bus.read(at,origin+cycle)
            if at==0x4e and len(bus.reads)>read_count:
                read_count=len(bus.reads);inject('read',bus.reads[-1])
            return value
        def write(at,value,cycle):
            nonlocal write_count
            bus.write(at,value,origin+cycle)
            if len(bus.stores)>write_count:
                write_count=len(bus.stores);inject('write',bus.stores[-1][0])
        _,clocks,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,
            flash=flash,hardware_stack=True,max_steps=20000000,io_read=read,io_write=write)
        clock+=clocks+32
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),name
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(0xf00,4352))
        for at,n in spans:allowed|=set(range(at,at+n))
        assert set(writes)<=allowed and set(reads)<=allowed,(name,'bounds',set(writes)-allowed,set(reads)-allowed)
        assert bus.port&16 and bus.pending is None and bus.pending_store is None
        stack=[at for at in writes if at>=0xf00]
        maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        calls[name]=calls.get(name,0)+1
        return final[24],clocks
    def restore(state,image):
        nonlocal mem,bus,clock
        mem=bytearray(state);bus=CacheSPI(bytearray(image),mem);clock=0
    def mapper(case):
        ok,c=call('PO_NativeFieldBatch_Begin',{24:WORK&255,25:WORK>>8,22:448&255,23:448>>8,
            20:OAM&255,21:OAM>>8,18:case['height'],16:case['top'],14:case['bottom']})
        assert ok;return c
    def plan_init(buffer):return call('PO_NativeFightPlan_Init',{24:PLAN&255,25:PLAN>>8,22:COMMANDS&255,23:COMMANDS>>8,20:FOREGROUND&255,21:FOREGROUND>>8,18:buffer})
    def stage(case):return call('PO_NativeFightPlan_Stage',{24:PLAN&255,25:PLAN>>8,22:READER&255,23:READER>>8,
        20:SOURCE&255,21:SOURCE>>8,18:case['top'],16:case['tired'],14:WORK&255,15:WORK>>8,12:448&255,13:448>>8})
    def consume(wide):return call('PO_NativeFightPlan_Consume',{24:PLAN&255,25:PLAN>>8,22:64 if wide else 48,20:wide,18:FIELD&255,19:FIELD>>8})
    for number,selected_case in enumerate(selected):
        match=selected_case['match'];tired=selected_case['tired']
        case=next(c for c in fixtures if c['match']==match and c['snapshot_file']==selected_case['snapshot_file'] and
                  c['snapshot']==selected_case['snapshot'] and c['tired']==tired)
        snap_path=ROOT/'build/native-roster-display-v54'/case['snapshot_file'];bind(snap_path)
        snapshot=unpack(snap_path)[case['snapshot']]
        image=bytearray(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin'))
        legacy=bind(ROOT/f'build/native-foreground-allocated-v62/fight-{match:02}.bin')
        assert scalar.reference_init(array(legacy),match)
        old_fg=(C.c_ubyte*432)();assert scalar.reference_frame(array(snapshot[2048:2304]),case['height'],case['low_fe'],case['high_fe'],match,case['bottom'],old_fg)
        assert host.start(array(image),match,array(bytes(snapshot[at-8192] for at in positions)))
        fg=(C.c_ubyte*432)();assert host.foreground_frame(array(snapshot[2048:2304]),case['height'],case['low_fe'],case['high_fe'],match,case['bottom'],fg)
        remap=json.loads(bind(ROOT/f'build/native-stable-foreground-allocated-v72/mapping-{match:02}.json'))['mapping']
        collected=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/collection-{match:02}.json'))['mapping']
        expected=bytearray()
        for i in range(144):
            old_id=int.from_bytes(bytes(old_fg[i*3:i*3+2]),'little')
            rid,x=struct.unpack_from('<HB',bytes(fg),i*3)
            assert rid==collected[str(int(remap.get(str(old_id),old_id)))] and x==old_fg[i*3+2]
            settings=bytes((i+80,case['height'],case['low_fe'],case['high_fe'],match,case['bottom'],case['top'],tired))
            output=array(b'\xa5'*11)
            assert host.produce(array(snapshot[2048:2304]),array(settings),rid,x,output)
            raw=bytes(output);assert raw[2:4]==bytes(2);expected.extend(raw[:2]+raw[4:])
        expected=bytes(expected)
        semantic_path=args.output/f'c{number:02}.rows';semantic_path.write_bytes(expected);bind(semantic_path)
        pose=int.from_bytes(image[31255:31258],'little');image[pose:pose+432]=bytes(fg)
        image[7962:8173]=bytes(snapshot[at-8192] for at in positions)
        seed=bytearray(65536);seed[0x5d:0x5f]=(4351).to_bytes(2,'little');seed[0x22]=0xb5
        restore(seed,image)
        if end>start:
            at=symbols['__data_load_start'];mem[start:end]=flash[at:at+end-start]
        put('po_epoch',77);put('po_native_prepare_open',1);put('po_opponent',match)
        for at,n in spans:mem[at-1:at+n+1]=b'\xa5'*(n+2)
        mem[OAM:OAM+256]=snapshot[2048:2304]
        mem[SOURCE:SOURCE+8]=struct.pack('<H6B',OAM,80,case['height'],case['low_fe'],case['high_fe'],match,case['bottom'])
        mem[FOREGROUND:FOREGROUND+6]=struct.pack('<IBB',pose,77,1)
        assert call('PO_TableReset',{})[0] is not None
        assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
        assert call('PO_NativeDirectRecords_Init',{24:RECORDS&255,25:RECORDS>>8,22:match})[0]
        assert call('PO_NativeSourceCache_Init',{24:CACHE&255,25:CACHE>>8,22:WORK&255,23:WORK>>8,20:RECORDS&255,21:RECORDS>>8})[0]
        blank=int.from_bytes(mem[READER+18:READER+20],'little')
        assert call('PO_NativeDirectCommands_Init',{24:COMMANDS&255,25:COMMANDS>>8,22:CACHE&255,23:CACHE>>8,
            20:blank&255,21:blank>>8,18:BATCH&255,19:BATCH>>8,16:args.capacity})[0]
        for warm in (False,True):
            buffer=(number+warm)&1;wide=(number+warm)&1
            begin=mapper(case);assert plan_init(buffer)[0]
            ready_mem,ready_image=bytes(mem),bytes(bus.image)
            before_source=bytes(mem[SOURCE:SOURCE+8]);before_oam=bytes(mem[OAM:OAM+256])
            command=65536+int.from_bytes(mem[PLAN+4:PLAN+6],'little');stage_at=command+224
            original=bytes(bus.image);stores=len(bus.stores)
            ok,stage_clocks=stage(case);assert ok,(match,tired,warm,'Stage',mem[PLAN:PLAN+13].hex())
            assert mem[PLAN+8]==1 and mem[PLAN+9]==144 and mem[PLAN+10]==0 and mem[READER+26]==0
            assert bytes(bus.image[stage_at:stage_at+1296])==expected
            changes=bus.stores[stores:];assert len(changes)==1296 and {at for at,v in changes}==set(range(stage_at,stage_at+1296))
            assert all(a==b for i,(a,b) in enumerate(zip(bus.image,original)) if not stage_at<=i<stage_at+1296)
            assert mem[SOURCE:SOURCE+8]==before_source and mem[OAM:OAM+256]==before_oam
            staged_mem,staged_image=bytes(mem),bytes(bus.image)
            mem[FIELD:FIELD+4]=b'\xa5'*4
            ok,consume_clocks=consume(wide);assert ok,(match,tired,warm,'Consume',
                dict(plan=mem[PLAN:PLAN+13].hex(),commands=mem[COMMANDS:COMMANDS+50].hex(),
                     cache=mem[CACHE:CACHE+20].hex(),records=mem[RECORDS:RECORDS+16].hex()))
            assert mem[PLAN+8]==2 and mem[COMMANDS+43]==2 and mem[CACHE+18]==4
            candidate_image=bytes(bus.image);candidate_field=bytes(mem[FIELD:FIELD+4]);candidate_mem=bytes(mem)
            restore(staged_mem,staged_image)
            assert call('PO_NativeDirectCommands_Begin',{24:COMMANDS&255,25:COMMANDS>>8,22:buffer,20:64 if wide else 48,18:wide})[0]
            for i in range(144):
                raw=expected[i*9:i*9+9];mem[ROW:ROW+11]=raw[:2]+bytes(2)+raw[2:]
                assert call('PO_NativeDirectCommands_PushReference',{24:COMMANDS&255,25:COMMANDS>>8,22:ROW&255,23:ROW>>8})[0]
            mem[FIELD:FIELD+4]=b'\xa5'*4
            assert call('PO_NativeDirectCommands_Finish',{24:COMMANDS&255,25:COMMANDS>>8,22:FIELD&255,23:FIELD>>8})[0]
            assert bytes(mem[FIELD:FIELD+4])==candidate_field
            assert bytes(bus.image)==candidate_image,(match,tired,warm,'command/cache difference')
            assert int.from_bytes(candidate_field[:2],'little')==command-65536
            artifact=args.output/f'c{number:02}-w{int(warm)}.commands';artifact.write_bytes(candidate_image[command:command+1520]);bind(artifact)
            field_cases.append(dict(match=match,tired=tired,snapshot_file=case['snapshot_file'],snapshot=case['snapshot'],
                warm=warm,buffer=buffer,wide=wide,capacity=args.capacity,begin_clocks=begin,stage_clocks=stage_clocks,
                consume_clocks=consume_clocks,command_sha256=hashlib.sha256(candidate_image[command:command+1520]).hexdigest(),
                semantic_sha256=hashlib.sha256(expected).hexdigest(),field=candidate_field.hex()))
            restore(candidate_mem,candidate_image)
            print('PASS plan',match,tired,'warm',warm,'clocks',begin,stage_clocks,consume_clocks,flush=True)
        (args.output/'progress.json').write_text(json.dumps(field_cases,indent=2)+'\n')
    if args.faults:
        for kind in ('read','write'):
            for event in ('epoch','close'):
                restore(ready_mem,ready_image)
                region=(pose,pose+432) if kind=='read' else (command+224,command+1520)
                fault=(kind,*region,event);fault_seen=False
                ok,c=stage(case)
                assert fault_seen and not ok and mem[PLAN+8]==0
                assert all(command+224<=at<command+1520 for at,value in bus.stores)
                fault_cases.append(dict(phase='stage',kind=kind,event=event));fault=None
        for kind in ('read','write'):
            for event in ('epoch','close'):
                restore(staged_mem,staged_image);mem[FIELD:FIELD+4]=b'\xa5'*4
                fault=(kind,command,command+1520,event);fault_seen=False
                ok,c=consume(wide)
                assert fault_seen and not ok and mem[PLAN+8]==0 and mem[FIELD:FIELD+4]==b'\xa5'*4
                fault_cases.append(dict(phase='consume',kind=kind,event=event));fault=None
        # This reproduces the legacy-ID namespace integration failure. An
        # out-of-resident-range fallback must be rejected before staging it.
        restore(ready_mem,ready_image)
        invalid_id=int.from_bytes(mem[RECORDS+10:RECORDS+12],'little')
        for i in range(144):bus.image[pose+i*3:pose+i*3+2]=invalid_id.to_bytes(2,'little')
        assert not stage(case)[0] and mem[PLAN+8]==0 and not bus.stores
        fault_cases.append(dict(phase='stage',kind='nonresident-source-ID',event='reject'))
        # Invalid initialization leaves the previous descriptor untouched.
        for change in ('buffer','foreground','epoch','capacity','phase'):
            restore(ready_mem,ready_image);original_plan=bytes(mem[PLAN:PLAN+13])
            arg_buffer=buffer
            if change=='buffer':arg_buffer=2
            elif change=='foreground':mem[FOREGROUND+5]=0
            elif change=='epoch':mem[FOREGROUND+4]=76
            elif change=='capacity':mem[COMMANDS+46]=11
            else:mem[COMMANDS+43]=1
            assert not plan_init(arg_buffer)[0] and mem[PLAN:PLAN+13]==original_plan and not bus.stores
            fault_cases.append(dict(phase='init',kind=change,event='atomic-reject'))
        print('PASS transfer/namespace/initialization faults',len(fault_cases),flush=True)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=build['compiler'],capacity=args.capacity,
        fields=len(field_cases),matching_rows=len(field_cases)*144,complete_command_and_cache_SPI_equals_C_reference=True,
        real_staging_and_compact_consume=True,same_epoch_restage_verified=True,fields_tested=field_cases,
        transfer_faults=fault_cases,maximum_stack_bytes=maximum_stack,calls=calls,
        foreground_table_supplied_by_oracle=True,native_frontend_integrated=False,field469_verified=False,
        whole_bout_pacing_verified=False,full_preparation_deadline_verified=False,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS plan fields',len(field_cases),'stack',maximum_stack,flush=True)


if __name__=='__main__':main()
