#!/usr/bin/env python3
"""Run the live native core's early display hook through the FG62 resolver.

Host integration only: persistent OAM, original tile consumption, resident
ROM/table reads, real seed/index/record assets. No frame-number selection or
mid-bout resynchronization. This does not run the AVR raster or field clock.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from avr_tools import host_compiler
from audit_native_foreground_atlas import foreground_from_key
from capture_native_mac_contexts import live_entry
from extract_chr_graphics import read_ines
import fuzz_fight_states as fuzz
from fuzz_mac_motion import configure_fields
from native_port_palette import palette as port_palette
from native_row_inputs import foreground_key
from nes_fight_reference import NesFight
from pack_native_packet_rows import restore
from probe_native_foreground_supplement import decode
from test_native_video_core import build as build_core,shadow_addresses

ROOT=Path(__file__).resolve().parents[1]


def build(out,layouts):
    _,compiled=build_core(out,layouts,True)
    shim=out/'video_host.c';code=shim.read_text()
    code=code.replace('#include "PunchOutNativeVideo.h"','#include "PunchOutNativeVideo.h"\n#include "PunchOutNativeForegroundIndex.h"')
    insert='''
unsigned char video_foreground[144*3];
extern unsigned char video_image[131072];
extern volatile u8 po_opponent;
static PO_NativeForegroundIndex foreground_index;
static u8 foreground_initialized;
'''
    code=code.replace('static u8 video_error;',insert+'\nstatic u8 video_error;')
    needle=' return video_error;\n}'
    assert code.count(needle)==1
    code=code.replace(needle,''' if(!foreground_initialized){
  assert(PO_NativeForegroundIndex_Init(&foreground_index,po_opponent));
  foreground_initialized=1;
 }
 unsigned char key[PO_NATIVE_FOREGROUND_MAX_BYTES],before[2048];memcpy(before,r,2048);
 PO_NativeRowSource source={video_working,80,video_present[258],video_present[256],video_present[257],po_opponent,video_present[259]};
 for(unsigned y=80;y<224;++y){
  source.y=y;u16 n=PO_NativeForeground_Key(&source,key,sizeof(key));
  assert(n!=PO_NATIVE_ROW_BAD);PO_NativeForegroundSelection selected;
  if(n){assert(PO_NativeForegroundIndex_Find(&foreground_index,key,n,y&7,&selected));}
  else{selected.record=video_image[32792]|((u16)video_image[32793]<<8);selected.x=88;}
  unsigned at=(y-80)*3;video_foreground[at]=selected.record;
  video_foreground[at+1]=selected.record>>8;video_foreground[at+2]=selected.x;
 }
 assert(!memcmp(before,r,2048));
 return video_error;
}''')
    shim.write_text(code)
    replay=out/'replay.c';code=replay.read_text()
    code=code.replace('extern unsigned char video_entry[2048]',
                      'extern unsigned char video_foreground[144*3];\nextern unsigned char video_entry[2048]')
    needle='  if(slot!=255)putchar(video_ppu[a-0x2000]);\n }'
    assert code.count(needle)==1
    code=code.replace(needle,needle+'\n fwrite(video_foreground,1,144*3,stdout);')
    replay.write_text(code)
    files=[p for p in (ROOT/'src').glob('PunchOut*.c') if not any(x in p.name for x in
        ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
    files.extend(ROOT/'src'/('PunchOut'+name+'.c') for name in
        ('MacSequence','Input','NativeContact','NativeRewards','NativeFight','NativeOpponent',
         'NativeCrowd','NativeOAM','NativeTiles','NativeVideoSeed','NativeForeground','NativeForegroundIndex'))
    files.extend(ROOT/'src'/n for n in ('PlayableNativeVideoSeed.c','PlayableStorage.c'))
    exe=out/'foreground.exe'
    subprocess.run([host_compiler(),'-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1',
        '-DPO_COMPLETE_ROSTER=1','-DSTATE_FUZZ_INVINCIBLE=0','-DPO_ROM_MAC_MOTION=1',
        '-DPO_ROM_OPP_PATTERN=1','-DPO_NATIVE_VIDEO=1','-DPO_MAC_SEQUENCE_SPI=1','-DPO_SHARED_SCENE_READ=1',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel'),*map(str,files),str(replay),str(shim),'-o',str(exe)],check=True)
    return exe,[*compiled,*files,replay,shim,exe]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('captures','layouts','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert expected is None or actual==expected,path
        bindings[str(path.resolve())]=actual;return raw
    reports=[]
    for folder in (a.captures,a.layouts):
        value=json.loads(bind(folder/'validation.json'));assert value['passed']
        for path,digest in value['source_bindings'].items():bind(Path(path),digest)
        reports.append(value)
    exe,compiled=build(out,a.layouts)
    for path in [Path(__file__),*compiled,ROOT/'assets/punchout.nes',ROOT/'tools/test_native_video_core.py',
        ROOT/'src/PunchOutNativeForeground.h',ROOT/'src/PunchOutNativeForegroundIndex.h',
        ROOT/'tools/native_foreground.py',ROOT/'tools/native_row_inputs.py',ROOT/'tools/native_port_palette.py',
        ROOT/'tools/nes_fight_reference.py',ROOT/'tools/capture_native_mac_contexts.py']:
        if path.is_file():bind(path)
    configure_fields(True,['-DPO_ROM_OPP_PATTERN=1'])
    primary=dict(fuzz.PRIMARY)
    primary.update(graphics_geometry=(0x80,0x81,0x82),graphics_state=(0xa0,0xa1,0xa2,0xa3,0xa4,0xa5,0xa6,0xa7,0xa8,0xa9,0xaa,0xb0,0xb1,0xb2,0xb3),
        tile_queue=(0x63,0x64,0x66,0x67,0x69),native_error=(0xcf,))
    positions=shadow_addresses();old_stride=2048+256+260+211;stride=old_stride+144*3
    chr_rom=read_ines(ROOT/'assets/punchout.nes').chr_rom;cases=[];pixel_cache={};source_cache={}
    for source_case in reports[0]['cases']:
        match=source_case['match']
        if match not in a.matches:continue
        tag=f"m{match:02}-{source_case['profile']}"
        input_file=Path(source_case['source_input']);buttons=bind(input_file)
        expected_digest=reports[0]['source_bindings'][str(input_file.resolve())]
        assert hashlib.sha256(buttons).hexdigest()==expected_digest
        entry=bind(input_file.with_suffix('.entry'),reports[0]['source_bindings'][str(input_file.with_suffix('.entry').resolve())])
        image_file=a.layouts/f'fight-{match:02}.bin';image=bind(image_file)
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));assert hashlib.sha256(image).hexdigest()==layout['sha256']
        packet=bytearray(layout['packed_records']['bytes'])
        for part in layout['packed_records']['segments']:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        memory,cpu=live_entry(match);assert bytes(memory[:2048])==entry
        nes=NesFight(match);nes.m,nes.cpu=memory,cpu;memory.cpu=cpu
        entry_file=out/(tag+'.entry');entry_file.write_bytes(entry)
        ppu_file=out/(tag+'.ppu');ppu_file.write_bytes(memory.ppu[0x2000:0x2800])
        actual=subprocess.check_output([str(exe),str(match),str(entry_file),str(ppu_file),str(image_file.resolve())],input=buttons)
        assert len(actual)==len(buttons)*stride,(tag,len(actual),len(buttons)*stride)
        blue=image[32816];colors=port_palette(match);rows=fields=0
        for tick,button in enumerate(buttons):
            prior_scroll=memory[0x15];want=nes.frame(button);at=tick*stride
            got=actual[at:at+2048]
            diffs={name:(fuzz.value(name,want,aa),fuzz.value(name,got,aa)) for name,aa in primary.items()
                   if fuzz.value(name,want,aa)!=fuzz.value(name,got,aa)}
            assert not diffs,(tag,tick+1,diffs)
            display=bytes(memory.visible_oam)+bytes((memory.banks[1],memory.banks[3],16 if memory[0x2000]&32 else 8,prior_scroll))
            assert actual[at+2048:at+2304]==want[512:768],(tag,tick+1,'working OAM')
            assert actual[at+2304:at+2564]==display,(tag,tick+1,'early display OAM/registers')
            assert actual[at+2564:at+old_stride]==bytes(memory.ppu[a] for a in positions),(tag,tick+1,'Mac shadow')
            oam=display[:256];low,high,height=display[256:259]
            for y in range(80,224):
                raw=foreground_key(oam,height,low,high,y);identity=(match,y&7,raw)
                if identity not in pixel_cache:pixel_cache[identity]=foreground_from_key(chr_rom,raw,y&7,colors,blue)
                rid,x=struct.unpack_from('<HB',actual,at+old_stride+(y-80)*3)
                source_identity=(match,rid,x)
                if source_identity not in source_cache:
                    pixels=decode(restore(packet,rid),image[31744:32512],blue);canvas=bytearray((blue,))*224
                    for col,v in enumerate(pixels,x-24):
                        if 0<=col<224:canvas[col]=v
                        else:assert v==blue
                    source_cache[source_identity]=bytes(canvas)
                assert source_cache[source_identity]==pixel_cache[identity],(tag,tick+1,y,rid,x,'foreground pixels/placement')
                rows+=1
            fields+=1
        for path in (entry_file,ppu_file):bind(path)
        item=dict(match=match,profile=source_case['profile'],fields=fields,foreground_rows=rows,first_difference=None)
        cases.append(item);print('PASS live core foreground',item,flush=True)
        (out/'progress.json').write_text(json.dumps(cases,indent=2)+'\n')
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,host_core_integration=True,original_ROM_executed=True,early_boundary=0xa644,
        native_resident_ROM_reads=True,real_seed_and_foreground_index=True,snapshot_or_frame_selectors=False,
        mid_bout_resynchronization=False,invincible=False,Present_RAM_unchanged=True,
        fields=sum(c['fields'] for c in cases),foreground_scanlines=sum(c['foreground_rows'] for c in cases),
        original_ROM_foreground_pixels_and_positions_verified=True,Mac_PPU_shadow_verified=True,
        final_composited_fight_pixels_verified=False,AVR_full_target_verified=False,field469_timing_verified=False,
        whole_bout_pacing_verified=False,ship_eligible=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
