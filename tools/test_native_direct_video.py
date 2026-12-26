#!/usr/bin/env python3
"""Compare complete hybrid ISR fields with the existing native ISR.

Synthetic immutable row sources, blank actor entries and caller-set field
metadata isolate actual mixer/HSYNC/pipeline timing. This is not an executed
gameplay/frontend, native actor pixel proof, cache or cartridge allocation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import struct

from build_native_direct_video import build as build_hybrid
from build_native_mac_video_probe import build as build_reference
from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import resource
from test_native_packet_raster import TimedSPI

ROOT=Path(__file__).resolve().parents[1]


def line_base_audit(program,symbols):
    names=[name for name in symbols if name in ('po_mac_row_0','po_native_blank') or
        name.startswith(('native_single_row_','native_dual_a_','native_dual_b_','native_mac_row_'))]
    pending=[symbols[name] for name in names];seen=set()
    while pending:
        at=pending.pop()
        if at in seen:continue
        seen.add(at);op,args,size,target=program[at]
        assert op not in ('mul','muls','mulsu') and not any(re.fullmatch(r'r[01]',arg) for arg in args),('line base touched',at,op,args)
        if op in ('jmp','rjmp','call','rcall') or op.startswith('br'):
            assert target is not None;pending.append(target)
        if op not in ('ret','jmp','rjmp','ijmp'):pending.append(at+size)
    return dict(entries=len(names),reachable_instructions=len(seen),r0_r1_untouched=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    font=ROOT/'build/native-mac-spi-176-rows-v37';build_hybrid(font,out/'hybrid');build_reference(font,out/'reference')
    loaded={name:load(out/name/'raster.elf') for name in ('hybrid','reference')}
    font_audits=[line_base_audit(*loaded['hybrid'])]
    extra_font=ROOT/'build/native-glyph-templates-v54/compiled/rows.elf'
    font_audits.append(line_base_audit(*load(extra_font)));bind(extra_font)
    flashes={name:bind(out/name/'raster.bin').ljust(65536,b'\0') for name in loaded}
    cartridge=bind(ROOT/'default/PUNCHOUT.UZE');crowd=resource(cartridge,96)
    image=bind(ROOT/'build/native-extended-rows-v55/fight-00.bin');tables=image[31744:32512]
    blue=image[32768+48];mutable=image[31232+320];assert blue==216 and 64<=mutable<=220
    rng=random.Random(0x4695620);cases=[];minimum_gap=999999
    for scenario,(wide,start,flag,pcm) in enumerate(((False,48,7,False),(True,64,0,False),(True,32,0,True))):
        rows={};sources=bytearray(131072);kinds={}
        for y in range(80,232):
            blank=y==80 or y>=224
            fast=not blank and y%3!=0
            lo=max(16,start-32) if wide else max(16,start-16);hi=start+4 if wide else start+20
            x=rng.randrange(lo,hi+1) if fast else rng.randrange(16,144)
            bank=y&1;raw=bytearray(22)
            if not blank:
                if fast:raw[2:15]=rng.randbytes(13)
                else:raw[:]=rng.randbytes(22)
            normal=bank*65536+0x2000+(y-80)*22;trimmed=bank*65536+0x5000+(y-80)*32
            sources[normal:normal+22]=raw
            sources[trimmed:trimmed+22]=rng.randbytes(22);sources[trimmed+2:trimmed+15]=raw[2:15]
            rows[y]=(bytes(raw),x,normal,trimmed,fast);kinds[y]=fast
        audio_seed={name:rng.randrange(256) for name in loaded['reference'][1] if name.startswith('Apu')}
        results=[]
        for variant in ('reference','hybrid'):
            program,symbols=loaded[variant];mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
            spi=bytearray(sources);stride=10 if variant=='hybrid' else 9;command=0xf000;crowd_front=0xe000
            def addr(name):return symbols[name]&65535
            def put(name,value,n=1):mem[addr(name):addr(name)+n]=value.to_bytes(n,'little')
            storage=addr('po_storage');workspace=addr('po_ring_lookup')
            put('po_enabled',1);put('po_blue',blue);put('po_epoch',77);put('sync_pulse',250)
            put('po_ring_palette',workspace>>8);put('po_ring_base',0,2);put('po_crowd_front',crowd_front,2)
            put('po_command_front',command,2);put('po_triplet_mutable',mutable);put('po_mac_color',0)
            mem[addr('po_mac_fade'):addr('po_mac_fade')+4]=bytes((114,183,23,255))
            mem[0x22]=0xb5;mem[0x25]=1
            for name,value in audio_seed.items():
                if name in symbols:put(name,value)
            put('ApuNoiseMode',128 if pcm else 0)
            if pcm:
                put('po_pcm_div',1);put('po_pcm_read',75)
                mem[addr('po_pcm'):addr('po_pcm')+76]=bytes((i*37+11)&255 for i in range(76))
            mem[0x100:0x400]=tables
            profile_at=512+crowd[8]*32+3840;upper=crowd[profile_at+320:profile_at+896]
            mem[workspace+64:workspace+256]=upper[:192];mem[workspace-192:workspace]=upper[192:384]
            mem[0x140:0x200]=upper[384:]
            mem[storage+552:storage+588]=upper[384+mutable-64:384+mutable-64+36]
            mem[storage+588:storage+594]=bytes(tables[mutable+6*k] for k in range(6))
            spi[65536:65536+1280]=bytes((64,))*1280
            spi[65536+crowd_front:65536+crowd_front+2560]=bytes((64,))*2560
            blank=symbols['po_native_blank' if variant=='hybrid' else 'po_mac_row_0']//2
            for index,y in enumerate([*range(81,232),80]):
                raw,x,normal,trimmed,fast=rows[y]
                use_fast=fast and variant=='hybrid';physical=trimmed if use_fast else normal
                code=2*(45-2)//2+13-1 if use_fast else 21
                record=struct.pack('<HBHBHB',physical&65535,(x-16)|((physical>>16)*128),blank,88,blank,88)
                if variant=='hybrid':record+=bytes((code,))
                assert len(record)==stride
                at=65536+command+index*stride;spi[at:at+stride]=record
            meta=addr('po_triplet_meta');mem[meta+1]=flag;mem[meta+2]=start
            gap=176-start if wide else 0;mem[0x4b]=gap
            if variant=='hybrid':put('po_native_initial_trim',2*(45-2)//2+13-1 if kinds[81] else 21);put('po_native_erase_gap',gap)
            bus=TimedSPI(spi,mem);video=[];sync=[];audio=[]
            def write(at,value,cycle):
                bus.write(at,value,cycle)
                if at==0x28:video.append((cycle,value))
                if at==0x25:sync.append((cycle,value&1))
            def instruction(pc,cycle,r,m):
                opcode,args,_,_=program[pc]
                if opcode=='sts' and int(args[0],0)==0xb3:audio.append((cycle+2,r[int(args[1][1:])]))
            _,cycles,_,writes,_=run(program,symbols['sub_video_realtime'],mem,0,77,addr('po_lines'),addr('po_epoch'),
                registers={i:0 for i in range(32)},preserved_registers=(),flash=flashes[variant],
                io_read=bus.read,io_write=write,instruction_hook=instruction,max_steps=600000,hardware_stack=True)
            assert len(video)==192*241 and mem[0x5d]|mem[0x5e]<<8==4351
            assert mem[addr('po_epoch')]==78 and bus.port&16 and bus.pending is None,('exit',variant,mem[addr('po_epoch')],bus.port,bus.pending)
            results.append(dict(cycles=cycles,video=video,sync=sync,audio=audio))
            minimum_gap=min(minimum_gap,bus.minimum_read_gap)
        left,right=results
        assert left==right,('full field differs',scenario,left['cycles'],right['cycles'],
            [(i,a,b) for i,(a,b) in enumerate(zip(left['video'],right['video'])) if a!=b][:12],
            [(i,a,b) for i,(a,b) in enumerate(zip(left['sync'],right['sync'])) if a!=b][:6])
        case=dict(scenario=scenario,wide=wide,erase_start=start,KO=not flag,PCM=pcm,cycles=right['cycles'],
            scanlines=192,pixels=192*241,all_video_sync_audio_exact=True,physical_stack=True)
        cases.append(case);print('PASS complete hybrid ISR',case,flush=True)
    for name in ('test_native_direct_video.py','build_native_direct_video.py','native_direct_video.py',
        'native_direct_masked.py','build_native_mac_video_probe.py','native_mac_video.py','native_mac_dual.py',
        'native_mac_strip.py','triplet_video.py','generate_triplet_pixels.py','pose_avr_test_cpu.py',
        'test_native_packet_raster.py'):bind(ROOT/'tools'/name)
    for name in loaded:
        for path in (out/name/'raster.elf',out/name/'raster.S',out/name/'2a03_inline.s',
            out/name/'PlayableMode/videoMode.s',out/name/'PlayableMode/packed_pixels.inc',out/name/'PlayableMode/mac_rows.inc'):bind(path)
    for path in (font/'mac_rows.inc',ROOT/'src/triplet_layout.ld',ROOT/'kernel/uzeboxVideoEngineCore.s'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        actual_mixer_and_HSYNC_executed=True,complete_ISR_timing_verified=True,
        reference='existing native nine-byte-command ISR',source='synthetic immutable expanded/trimmed rows',
        blank_actor_entries=True,original_ROM_gameplay_pixels_verified=False,outer_IRQ_frame_excluded=True,
        minimum_SPI_read_gap=minimum_gap,cases=cases,cache_implemented=False,
        actor_line_base_audits=font_audits,
        whole_target_memory_fit_verified=False,field469_gameplay_handoff_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
