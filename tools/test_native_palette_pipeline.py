#!/usr/bin/env python3
"""Feed AVR C-encoded PH48 packets into the tested six-clock SPI raster.

Input pixels/phase and SPI publication are host fixtures. This proves the two
real components interoperate; it does not prove a live source or frame budget.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from pose_avr_test_cpu import load, run
from test_native_packet_raster import execute, TimedSPI, NATIVE, ROOT


def render_shared(mem,folder,packets,audio_state,mode,blue):
    """Run the IRQ component in the C encoder's actual memory, without resets."""
    program,symbols=load(folder/'raster.elf')
    def at(name):return symbols[name]&65535
    def put(name,value,size=1):mem[at(name):at(name)+size]=value.to_bytes(size,'little')
    assert at('po_packet_colors')==0xe51
    for name,value in audio_state.items():put(name,value)
    mem[(at('ApuNoiseLfsr')+1)&65535]=0
    put('po_epoch',77)
    put('sync_pulse',250)
    put('po_blue',blue)
    put('po_packet_rows',len(packets))
    put('po_packet_front',0xc000,2)
    put('po_packet_bank',1)
    put('po_packet_mode',mode*16)
    mem[0x22]=0xb5;mem[0x25]=1
    before=bytes(mem)
    image=bytearray(131072)
    raw=b''.join(packets)
    assert len(raw)==len(packets)*85 and 0x1c000+len(raw)<=131072
    image[0x1c000:0x1c000+len(raw)]=raw
    bus=TimedSPI(image,mem)
    video=[];sync=[];audio=[]
    def write(address,value,clock):
        bus.write(address,value,clock)
        if address==0x28:video.append((clock,value))
        if address==0x25:sync.append((clock,value&1))
    def instruction(pc,clock,registers,memory):
        opcode,args,_,_=program[pc]
        if opcode=='sts' and int(args[0],0)==0xb3:audio.append((clock+2,registers[int(args[1][1:])]))
    result=run(program,symbols['po_packet_raster'],mem,0,0,0,0,
        registers={i:0 for i in range(32)},preserved_registers=(),hardware_stack=True,
        io_read=bus.read,io_write=write,instruction_hook=instruction,max_steps=len(packets)*2000+20000)
    assert mem[0x5d]|mem[0x5e]<<8==4351 and mem[at('po_epoch')]==78
    assert bus.reads==list(range(0x1c000,0x1c000+len(raw)))
    allowed={0x22,0x25,0x28,0x4e,0x5d,0x5e,0xb3,at('po_epoch'),at('sync_pulse')}
    allowed.update(v&65535 for n,v in symbols.items() if n.startswith('Apu'))
    allowed.add((at('ApuNoiseLfsr')+1)&65535)
    allowed.update(at(n) for n in ('po_pcm_read','po_pcm_div'))
    allowed.update(256*page+slot for page in (1,2,3) for slot in (240,241))
    stack=[address for address in result[3] if 0x1000<=address<=0x10ff]
    allowed.update(stack)
    assert all(before[i]==mem[i] for i in range(65536) if i not in allowed)
    # Keep the original po_lines range and the newly available OAM page intact.
    assert mem[0xda5:0xf65]==before[0xda5:0xf65]
    assert mem[0x400:0x500]==before[0x400:0x500]
    origin=sync[0][0]
    return dict(video=[(c-origin,v) for c,v in video],sync=[(c-origin,v) for c,v in sync],
                audio=[(c-origin,v) for c,v in audio],cycles=result[1])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--codec',type=Path,required=True)
    p.add_argument('--dynamic',type=Path,required=True)
    p.add_argument('--c-build',type=Path,required=True)
    p.add_argument('--raster',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes()
        bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest()
        return raw
    reports=[]
    for folder in (a.codec,a.dynamic,a.c_build,a.raster):
        value=json.loads(bind(folder/'validation.json'))
        assert value['passed']
        for path,digest in value['source_bindings'].items():
            assert hashlib.sha256(bind(Path(path))).hexdigest()==digest,path
        reports.append(value)
    program,symbols=load(a.c_build/'palette.elf')
    flash=bind(a.c_build/'palette.bin').ljust(65536,b'\0')
    mem=bytearray(65536)
    mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
    maximum_stack=0
    def call(name,registers):
        nonlocal maximum_stack
        final={}
        value,clocks,steps,writes,reads=run(program,symbols[name],mem,0,0,0,0,
            registers=registers,registers_out=final,flash=flash,hardware_stack=True,max_steps=50000)
        assert (mem[0x5d]|mem[0x5e]<<8)==4351 and final[1]==0
        allowed=lambda at:0x5d<=at<=0x5f or 0x540<=at<0x545 or 0x548<=at<0x54d or 0xe71<=at<0xec1 or 0x1000<=at<=0x10ff
        assert all(allowed(at) for at in writes)
        stack=[at for at in writes if 0x1000<=at<=0x10ff]
        maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        return value,clocks
    _,shipping=load(NATIVE/'Playable.elf')
    rng=random.Random(0x4694802)
    audio={n:rng.randrange(128) for n in shipping if n.startswith('Apu')}
    cases=[]
    for match in (0,1,11):
        table=bind(a.codec/f'palette-{match:02}.bin')
        meta=json.loads(bind(a.codec/f'palette-{match:02}.json'))
        colors=[tuple(c) for c in meta['colors']]
        ids={c:i for i,c in enumerate(colors)}
        blue_id=meta['blank_key']&15
        blue=colors[blue_id]
        raw_paths=[Path(path) for path in reports[1]['source_bindings'] if Path(path).name==f'paired-rows-{match:02}.bin']
        assert len(raw_paths)==1
        raw=bind(raw_paths[0])
        old=bind(a.dynamic/f'rows-{match:02}.bin')
        contexts=[]
        at=0
        for index in range(len(raw)//448):
            phase=old[at]&3
            rare=old[at]>>2
            contexts.append((index,phase,rare))
            at+=81+rare*2
        assert at==len(old)
        chosen=[c for c in contexts if c[2]]
        chosen+=contexts[::max(1,len(contexts)//192)]
        chosen=chosen[:192]
        assert len(chosen)==192
        for mode in (0,1):
            rgb=bind(a.codec/f'rgb-{match:02}-{mode}.bin')
            mem[0x100:0x400]=rgb
            mem[0xda5:0xe71]=table
            mem[0x400:0x500]=bytes(rng.randrange(256) for _ in range(256))
            ok,_=call('PO_NativePalette_Init',{24:0x40,25:5,22:0xa5,23:13,20:204,21:0,18:0,19:1,16:mode})
            assert ok
            packets=[]
            expected=[]
            costs=[]
            for index,phase,rare in chosen:
                row=raw[index*448:(index+1)*448]
                pixels=bytes((blue_id,))*8+bytes(ids[pair] for pair in zip(row[:224],row[224:]))+bytes((blue_id,))*10
                pixels=pixels[phase:phase+240]
                mem[0xe71:0xf61]=pixels
                mem[0x548:0x54d]=struct.pack('<HHB',meta['blank_key'],meta['blank_key'],0)
                ok,clocks=call('PO_NativePalette_EncodeSpan',{
                    24:0x40,25:5,22:0x71,23:14,20:80,18:0x48,19:5,16:0x71,17:14})
                assert ok
                key0,key1,count=struct.unpack('<HHB',mem[0x548:0x54d])
                assert count==rare
                packets.append(bytes((phase|(count<<2),))+struct.pack('<HH',key0,key1)+bytes(mem[0xe71:0xec1]))
                expected.extend(bytes((blue[mode],))*8+row[mode*224:(mode+1)*224]+bytes((blue[mode],))*8+b'\0')
                costs.append(clocks)
            local=bytes(c[0] for c in colors).ljust(16,b'\0')+bytes(c[1] for c in colors).ljust(16,b'\0')
            assert mem[0xe51:0xe71]==local
            actual=render_shared(mem,a.raster/'packet',packets,audio,mode,blue[mode])
            reference=execute(a.raster/'reference',packets,rgb,local,mode,blue[mode],audio,0,True)
            assert [value for _,value in actual['video']]==expected
            assert [clock for clock,_ in actual['video']]==[clock for clock,_ in reference['video']]
            assert actual['sync']==reference['sync'] and actual['audio']==reference['audio']
            item=dict(match=match,tired=bool(mode),fixture_rows=len(chosen),
                actual_AVR_encoded_packets=True,pixels_sync_audio_exact=True,
                normal_tired_semantics_exact=True,encoding_clocks=sum(costs),
                shared_C_and_raster_memory=True,shared_local_palette=True,OAM_page_preserved=True,
                raster_call_clocks=actual['cycles'],
                first144_fixture_rows_encoding_clocks=sum(costs[:144]),
                minimum_row_clocks=min(costs),maximum_row_clocks=max(costs))
            cases.append(item)
            print('PASS',item,flush=True)
    bind(Path(__file__))
    bind(ROOT/'src/PunchOutNativePalette.c')
    bind(ROOT/'src/PunchOutNativePalette.h')
    bind(ROOT/'src/native_packet_raster.inc')
    bind(ROOT/'tools/test_native_packet_raster.py')
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        host_source_pixels_and_grid_selection=True,host_SPI_publication=True,
        actual_AVR_C_packet_encoder=True,actual_AVR_SPI_raster=True,
        timing_origin='First HSYNC falling edge; absolute field entry unverified',
        cases=cases,maximum_C_component_stack_bytes=maximum_stack,
        PH48_table_address=0xda5,PH48_table_bytes=204,local_palette_address=0xe51,
        pixel_scratch_address=0xe71,pixel_scratch_capacity=242,
        table_plus_pixels_bytes=446,old_po_lines_bytes=448,
        full_body_SPI_data_write_floor_clocks=144*85*16,
        optimistic_nominal_60Hz_field_clocks=(28636360+59)//60,
        last_full_native_raster_clocks=352833,
        whole_bout_pacing_verified=False,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
