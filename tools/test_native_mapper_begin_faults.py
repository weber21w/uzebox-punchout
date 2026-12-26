#!/usr/bin/env python3
"""Interrupt every real SPI receive in the worst captured mapper setup.

The unchanged epoch-safe table provider may retry its current transfer. The
whole mapper Begin must still reject that preparation and leave no usable
cache, with OAM/SPI/ABI intact. No final raster/field proof is inferred.
"""
import argparse,hashlib,json,random
from pathlib import Path
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack,metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('prepared','displays','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    prepared=report(a.prepared/'validation.json');displays=report(a.displays/'validation.json')
    chosen=max(displays['cases'],key=lambda c:c['SPI_payload_bytes']);match=chosen['match']
    path=ROOT/f'build/native-roster-display-v54/m{match:02}-{chosen["profile"]}.snapshots.z';bind(path)
    snap=unpack(path)[chosen['snapshot']];m=metadata(snap);height=16 if m['control']&32 else 8;oam=snap[2048:2304]
    image=bytearray(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin'))
    image[7962:8173]=bytes(snap[at-8192] for at in shadow_addresses());expected_image=bytes(image)
    elf=a.prepared/'rows.elf';bind(elf);program,symbols=load(elf);flash=bind(a.prepared/'rows.bin').ljust(65536,b'\0')
    mem=bytearray(65536);bus=None;work=0xa20;oam_at=0x900;point=None;fault_seen=False;rng=random.Random(0x4697703)
    data_start=symbols['__data_start']&65535;data_end=symbols['__data_end']&65535;bss_end=symbols['__bss_end']&65535
    maximum_stack=maximum_clocks=calls=0
    def put(name,value):mem[symbols[name]&65535]=value
    def read(at,clock):
        nonlocal fault_seen
        value=bus.read(at,clock)
        if point and not fault_seen and at==0x4e and len(bus.reads)==point[0]:
            fault_seen=True
            if point[1]=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)
        return value
    def call(name,args):
        nonlocal maximum_stack,maximum_clocks,calls
        regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=read,io_write=bus.write,max_steps=2000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None and not bus.stores
        assert not mem[symbols['po_error']&65535] and bytes(bus.image)==expected_image and mem[oam_at:oam_at+256]==oam
        allowed=set(range(0x20,0x60))|set(range(data_start,bss_end))|set(range(work,work+432))|set(range(0xf00,4352))
        assert set(writes)<=allowed
        assert mem[work-1]==mem[work+448]==165 and mem[work+432:work+448]==b'\xa5'*16
        stack=[at for at in writes if at>=0xf00];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        maximum_clocks=max(maximum_clocks,clocks);calls+=1;return final[24],clocks
    mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
    if data_end>data_start:mem[data_start:data_end]=flash[symbols['__data_load_start']:symbols['__data_load_end']]
    mem[oam_at:oam_at+256]=oam;mem[work-1:work+449]=b'\xa5'*450
    put('po_opponent',match);put('po_epoch',77);put('po_native_prepare_open',1);bus=CacheSPI(bytearray(image),mem)
    call('PO_TableReset',{});context=bytes(mem)
    args={24:work&255,25:work>>8,22:448&255,23:448>>8,20:oam_at&255,21:oam_at>>8,18:height,16:m['top_scroll'],14:m['bottom_scroll']}
    query={24:work&255,25:work>>8,22:oam_at&255,23:oam_at>>8,20:80,18:height,16:m['top_scroll'],14:m['bottom_scroll']}
    bus=CacheSPI(bytearray(image),mem);assert call('PO_NativeMapperBatch_Begin',args)[0]
    transfers=len(bus.reads);assert transfers==chosen['SPI_payload_bytes'] and transfers>0
    faults=0
    for at in range(1,transfers+1):
        for mode in ('epoch','close'):
            mem[:]=context;bus=CacheSPI(bytearray(image),mem);point=(at,mode);fault_seen=False
            assert not call('PO_NativeMapperBatch_Begin',args)[0] and fault_seen and mem[work+428]==0,(at,mode)
            point=None;assert call('PO_NativeMapperBatch_LineHigh',query)[0]==255;faults+=1
    # The same receive positions also invalidate correctly across FF->00.
    for at in (1,transfers):
        mem[:]=context;put('po_epoch',255);bus=CacheSPI(bytearray(image),mem);point=(at,'epoch');fault_seen=False
        assert not call('PO_NativeMapperBatch_Begin',args)[0] and fault_seen and mem[work+428]==0
        assert mem[symbols['po_epoch']&65535]==0;point=None;faults+=1
    for path in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=prepared['compiler'],
        captured_case=chosen,receive_boundaries=transfers,actual_SPI_interruptions=faults,all_failed_caches_invalid=True,
        all_receive_epoch_and_close_boundaries=True,epoch_wrap_verified=True,actual_AVR_and_kernel_SPI=True,
        ABI_OAM_SPI_workspace_and_stack_guards=True,maximum_component_stack_bytes=maximum_stack,
        maximum_call_clocks=maximum_clocks,AVR_calls=calls,new_static_SRAM_bytes=0,new_SPI_bytes=0,
        field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(v,indent=2)+'\n')
    print('PASS actual mapper setup SPI faults',transfers,'receive boundaries',faults,'faults',flush=True)


if __name__=='__main__':main()
