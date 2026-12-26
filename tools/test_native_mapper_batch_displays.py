#!/usr/bin/env python3
"""Compare real SPI-backed batch maps to original full-frame PPU fetches.

Use ALL425 v76 displays (including all319 captured referee displays). The
actual joined producer's ELF supplies setup/query instructions and the real
kernel provider. No fake background callback is used in this test.
"""
import argparse,hashlib,json,random,subprocess
from pathlib import Path
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack,metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
from test_native_display_glyphs import fetch_trace
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    prepared=report(a.prepared/'validation.json');assert prepared['per_field_ASM_mapper']
    displays=report(ROOT/'build/native-referee-all-displays-host-v76/validation.json')
    assert displays['every_captured_referee_display_included'] and displays['selected_fields']==425
    elf=a.prepared/'rows.elf';bind(elf);program,symbols=load(elf);flash=bind(a.prepared/'rows.bin').ljust(65536,b'\0')
    mem=bytearray(65536);bus=None;work=0xa20;oam_at=0x900;rng=random.Random(0x4697702)
    data_start=symbols['__data_start']&65535;data_end=symbols['__data_end']&65535;bss_end=symbols['__bss_end']&65535
    maximum_stack=begin_max=query_max=fields=compared=queried=0;positions=shadow_addresses();cases=[]
    def put(name,value):mem[symbols[name]&65535]=value
    def call(name,args):
        nonlocal maximum_stack,begin_max,query_max
        regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=2000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None and not bus.stores
        assert not mem[symbols['po_error']&65535]
        allowed=set(range(0x20,0x60))|set(range(data_start,bss_end))|set(range(0xf00,4352))
        if name.endswith('Begin'):allowed|=set(range(work,work+432))
        assert set(writes)<=allowed,(name,set(writes)-allowed)
        stack=[at for at in writes if at>=0xf00];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        if name.endswith('Begin'):begin_max=max(begin_max,clocks)
        elif name.endswith('LineHigh'):query_max=max(query_max,clocks);assert set(writes)<={0x5d,0x5e}
        return final[24],clocks
    for c in displays['cases']:
        path=ROOT/f'build/native-roster-display-v54/m{c["match"]:02}-{c["profile"]}.snapshots.z';bind(path);snapshots=unpack(path)
        original=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{c["match"]:02}.bin')
        for f in c['fields']:
            snap=snapshots[f['snapshot']];m=metadata(snap);oam=snap[2048:2304];height=16 if m['control']&32 else 8
            trace=fetch_trace(snap[:2048],oam,m)
            mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
            if data_end>data_start:mem[data_start:data_end]=flash[symbols['__data_load_start']:symbols['__data_load_end']]
            image=bytearray(original);image[7962:8173]=bytes(snap[at-8192] for at in positions)
            bus=CacheSPI(image,mem);before=bytes(image);mem[oam_at-1:oam_at+257]=b'\xa5'+oam+b'\xa5';mem[work-1:work+449]=b'\xa5'*450
            put('po_opponent',c['match']);put('po_epoch',77);put('po_native_prepare_open',1);call('PO_TableReset',{})
            begin_reads=len(bus.reads)
            ok,clocks=call('PO_NativeMapperBatch_Begin',{24:work&255,25:work>>8,22:448&255,23:448>>8,
                20:oam_at&255,21:oam_at>>8,18:height,16:m['top_scroll'],14:m['bottom_scroll']})
            assert ok,(c['match'],c['profile'],f['snapshot'],'Begin')
            cache=bytes(mem[work+398:work+428]);reads=len(bus.reads)
            for y in range(1,240):
                expected=trace[y][0];got=(cache[(y-1)>>3]>>((y-1)&7))&1
                assert got==expected,(c['match'],c['profile'],f['snapshot'],y,got,expected);compared+=1
            for y in range(80,224):
                got,_=call('PO_NativeMapperBatch_LineHigh',{24:work&255,25:work>>8,22:oam_at&255,23:oam_at>>8,
                    20:y,18:height,16:m['top_scroll'],14:m['bottom_scroll']})
                assert got==trace[y][0];queried+=1
            assert bytes(bus.image)==before and len(bus.reads)==reads and mem[oam_at-1:oam_at+257]==b'\xa5'+oam+b'\xa5'
            assert mem[work-1]==mem[work+448]==165 and mem[work+432:work+448]==b'\xa5'*16
            cases.append(dict(match=c['match'],profile=c['profile'],snapshot=f['snapshot'],begin_clocks=clocks,
                SPI_payload_bytes=reads-begin_reads,SPI_payload_with_TableReset=reads))
            fields+=1
        print('PASS real SPI/PPU batch maps',c['match'],c['profile'],fields,flush=True)
    for path in (Path(__file__),ROOT/'tools/test_native_display_glyphs.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=prepared['compiler'],
        displays=fields,original_PPU_latch_comparisons=compared,actual_body_line_queries=queried,
        all_captured_referee_displays_included=True,actual_kernel_SPI_and_real_shadow=True,query_SPI_reads=0,
        maximum_begin_clocks=begin_max,maximum_query_clocks=query_max,maximum_component_stack_bytes=maximum_stack,
        ABI_OAM_workspace_and_SPI_guards=True,new_static_SRAM_bytes=0,new_SPI_bytes=0,
        field469_verified=False,whole_bout_pacing_verified=False,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(v,indent=2)+'\n')


if __name__=='__main__':main()
