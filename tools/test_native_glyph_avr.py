#!/usr/bin/env python3
"""Allocate and execute exact native glyph lookup through real AVR SPI.

Only the first dispatch stage is implemented. It returns a glyph class and tile
bias, not final raster commands. Unknown strips must be rejected exactly.
"""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
from build_native_resident_layout import Layout,holes
from build_native_glyph_catalog import ROOT,normalize


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog',type=Path,required=True);p.add_argument('--layouts',type=Path,required=True)
    p.add_argument('--bands',type=Path,help='Verified full-nametable band extraction cases')
    p.add_argument('--states',type=Path,help='Verified full-fetch state-derived classification cases')
    p.add_argument('--full-match',type=int,default=0,help='Allocated opponent image receiving every band/state query')
    p.add_argument('--existing-glyphs',action='store_true',help='Verify pages already allocated in the input images')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    assert 0<=a.full_match<14
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    catalog=json.loads(bind(a.catalog/'validation.json'));assert catalog['passed']
    blob=bind(a.catalog/'glyphs.bin');assert hashlib.sha256(blob).hexdigest()==catalog['blob_sha256']
    queries=json.loads(bind(a.catalog/'queries.json'));keys=json.loads(bind(a.catalog/'keys.json'))
    band_queries=[]
    if a.bands:
        band_report=json.loads(bind(a.bands/'validation.json'));assert band_report['passed']
        band_queries=json.loads(bind(a.bands/'queries.json'))
    state_queries=[]
    if a.states:
        state_report=json.loads(bind(a.states/'validation.json'));assert state_report['passed']
        state_queries=json.loads(bind(a.states/'queries.json'))
    ids={bytes.fromhex(key):i+1 for i,key in enumerate(keys)}
    layouts=json.loads(bind(a.layouts/'validation.json'));assert layouts['passed']
    allocated=[];pages=(len(blob)+255)//256
    for match in range(14):
        raw=bind(a.layouts/f'fight-{match:02}.bin');case=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(raw).hexdigest()==case['sha256']==layouts['cases'][match]['sha256']
        layout=Layout();layout.image[:]=raw;layout.regions=[dict(r) for r in case['regions']]
        locations=[];allowed=set()
        for index in range(pages):
            data=blob[index*256:(index+1)*256].ljust(256,b'\0');offset=(0xD2+index-0x80)*2
            if a.existing_glyphs:
                target=struct.unpack_from('<H',raw,offset)[0]*256
                assert target==case['native_glyph_pages'][index] and raw[target:target+256]==data
            else:
                options=[(lo+255)//256*256 for lo,hi in holes(layout) if (lo+255)//256*256+256<=hi]
                assert options,('No page for glyph catalog',match,index)
                target=min(options);layout.place('native_glyph_page_'+str(index),data,address=target)
                assert struct.unpack_from('<H',raw,offset)[0]==65535
                struct.pack_into('<H',layout.image,offset,target//256)
                allowed.update(range(target,target+256));allowed.update((offset,offset+1))
            locations.append(target)
        assert all(i in allowed for i,(x,y) in enumerate(zip(raw,layout.image)) if x!=y),'Existing asset overwritten'
        path=out/f'fight-{match:02}.bin';path.write_bytes(layout.image)
        case.update(free_bytes=case['free_bytes']-(0 if a.existing_glyphs else pages*256),regions=layout.regions,
                    sha256=hashlib.sha256(layout.image).hexdigest(),native_glyph_pages=locations)
        (out/f'fight-{match:02}.json').write_text(json.dumps(case,indent=2)+'\n')
        row_map=a.layouts/f'rows-{match:02}.json'
        if row_map.exists():(out/row_map.name).write_bytes(bind(row_map))
        allocated.append(dict(match=match,free_bytes=case['free_bytes'],pages=locations,
            sha256=hashlib.sha256(layout.image).hexdigest(),existing_allocated_assets_unchanged=True))
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'shim.c';shim.write_text('#include "PunchOutNativeGlyph.h"\n_Static_assert(sizeof(PO_NativeGlyph)==9,"glyph ABI");\nvolatile u8 po_opponent,po_error,po_epoch;\n')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-fstack-usage',
        '-DPO_ROM_MAC_MOTION=1','-DPO_NATIVE_TILE_STORAGE=1','-DPO_SHARED_SCENE_READ=1',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    sources=[ROOT/'src'/n for n in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c','PlayableStorage.c','TrainingRow.s','CrowdBlend.s')]+[ROOT/'kernel/spiram.s',shim]
    objects=[]
    for source in sources:
        obj=out/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj);bind(source)
    elf=out/'glyph.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--relax,--gc-sections,-u,PO_NativeGlyph_Select,-u,PO_NativeGlyph_Load,-u,PO_NativeGlyph_State,-u,PO_TableReset,-e,PO_TableReset',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    binary=out/'glyph.bin';subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    flash=binary.read_bytes().ljust(65536,b'\0');program,symbols=load(elf)
    rng=random.Random(0xD200039);cases=retries=0;maximum=0;unknown=0;band_cases=band_maximum=0
    state_cases=state_maximum=line_cases=0
    for match in range(14):
        image=bytearray((out/f'fight-{match:02}.bin').read_bytes());mem=bytearray(65536)
        mem[0x22]=0xB5;mem[0x5D]=0xFF;mem[0x5E]=0x10;mem[symbols['po_opponent']&65535]=match
        bus=Bus(image,mem);armed=False
        def read(at,clock):
            nonlocal armed,retries
            value=bus.read(at,clock)
            if at==0x4E and armed:
                armed=False;retries+=1;e=symbols['po_epoch']&65535;mem[e]=(mem[e]+1)&255;return value^128
            return value
        def call(name,registers):
            bus.last=None;final={}
            _,cycles,_,_,_=run(program,symbols[name],mem,0,0,0,0,registers=registers,
                io_read=read,io_write=bus.write,flash=flash,registers_out=final,max_steps=100000,hardware_stack=True)
            return final[24]|(final[25]<<8),cycles
        armed=True;call('PO_TableReset',{})
        inputs=list(queries)
        if match==0:
            for _ in range(2048):
                q=dict(rng.choice(queries));tiles=bytearray.fromhex(q['tiles']);pal=bytearray.fromhex(q['palettes'])
                if tiles:
                    if rng.randrange(2):tiles[rng.randrange(len(tiles))]=rng.randrange(256)
                    else:pal[rng.randrange(len(pal))]=rng.randrange(4)
                q['bank']=rng.randrange(4);q['high']=rng.randrange(2);q['actor']=rng.randrange(2)
                key,first=normalize(q['actor'],q['bank'],q['high'],tiles,pal)
                q.update(tiles=tiles.hex(),palettes=pal.hex(),expected=ids.get(key,65535) if key else 0,first=first);inputs.append(q)
        for index,q in enumerate(inputs):
            tiles=bytes.fromhex(q['tiles']);palettes=bytes.fromhex(q['palettes']);assert len(tiles)==len(palettes)<=17
            mem[0x800:0x800+len(tiles)]=tiles;mem[0x820:0x820+len(palettes)]=palettes
            original=struct.pack('<HHBBBBB',0x800,0x820,len(tiles),q['bank'],q['high'],q['actor'],255)
            mem[0x840:0x849]=original
            armed=index%37==0
            result,cycles=call('PO_NativeGlyph_Select',{24:0x40,25:8})
            assert result==q['expected'] and mem[0x848]==q['first'],(match,index,result,q)
            assert mem[0x840:0x848]==original[:8] and mem[0x800:0x800+len(tiles)]==tiles and mem[0x820:0x820+len(palettes)]==palettes
            assert not mem[symbols['po_error']&65535] and not bus.writes
            maximum=max(maximum,cycles);cases+=1;unknown+=result==65535
        print('PASS live glyph lookup',match,len(inputs),'queries',flush=True)
        # All captured strip forms and64 arbitrary full-shadow mutations on
        # match0, plus one strip on every independently allocated image.
        for index,q in enumerate(band_queries if match==a.full_match else band_queries[:1]):
            image[7962:8173]=bytes.fromhex(q['shadow'])
            mem[0x7FF:0x823]=bytes([165])*36
            mem[0x840:0x849]=struct.pack('<HHBBBBB',0,0,42,123,234,q['actor'],37)
            armed=index%37==0
            result,cycles=call('PO_NativeGlyph_Load',{24:0x40,25:8,22:q['band'],20:0,21:8})
            tiles=bytes.fromhex(q['tiles']);palettes=bytes.fromhex(q['palettes']);count=len(tiles)
            assert result&255==1 and mem[0x840:0x849]==struct.pack('<HHBBBBB',0x800,0x811,count,123,234,q['actor'],255),(match,index,'band ABI')
            assert mem[0x7FF:0x823]==bytes([165])+tiles+bytes([165])*(17-count)+palettes+bytes([165])*(17-count)+bytes([165]),(match,index,'band input')
            assert not mem[symbols['po_error']&65535] and not bus.writes
            band_cases+=1;band_maximum=max(band_maximum,cycles)
        if band_queries:print('PASS real SPI shadow bands',match,band_cases,'total cases',flush=True)
        for index,q in enumerate(state_queries if match==a.full_match else state_queries[:24]):
            image[7962:8173]=bytes.fromhex(q['shadow']);mem[0x7FF:0x823]=bytes([165])*36
            mem[0x840:0x849]=struct.pack('<HHBBBBB',0,0,42,q['bank'],255,q['actor'],37)
            armed=index%37==0
            registers={24:0x40,25:8,22:q['band'],20:q['scroll'],18:0,19:8}
            incoming=q.get('incoming_high')
            if incoming is None:
                result,cycles=call('PO_NativeGlyph_State',registers)
            else:
                registers[16]=incoming
                result,cycles=call('PO_NativeGlyph_LineState',registers)
                line_cases+=1
            high=mem[0x846];skip=q['skip']
            assert result==q['expected'] and (q['high'] is None or high==q['high']),(match,index,'state result',result,q)
            assert mem[0x840:0x849]==struct.pack('<HHBBBBB',0x800+skip,0x811+skip,q['count'],q['bank'],high,q['actor'],q['first']),(match,index,'state ABI')
            assert mem[0x7FF]==mem[0x822]==165 and not mem[symbols['po_error']&65535] and not bus.writes
            state_cases+=1;state_maximum=max(state_maximum,cycles)
        if state_queries:print('PASS real SPI state glyphs',match,state_cases,'total cases',flush=True)
    for path in (Path(__file__),ROOT/'src/PunchOutNativeGlyph.h',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/build_native_glyph_catalog.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        first_dispatch_stage_only=True,final_row_templates_supplied=False,real_spi_assembly=True,
        exact_keys_no_probabilistic_fingerprints=True,query_cases=cases,unknown_strips_rejected=unknown,
        corrupt_reads_retried=retries,maximum_select_clocks_with_spi=maximum,
        catalog_bytes=len(blob),catalog_pages=pages,minimum_remaining_bytes=min(c['free_bytes'] for c in allocated),
        shadow_band_cases=band_cases,maximum_band_load_clocks_with_spi=band_maximum,
        state_classification_cases=state_cases,maximum_state_clocks_with_spi=state_maximum,
        explicit_line_latch_cases=line_cases,
        full_state_query_match=a.full_match,
        physical_avr_stack=True,
        all_existing_assets_unchanged=True,allocated_cases=allocated,
        cases=allocated,known_resources_allocated=True,pose_deltas=layouts['pose_deltas'],pose_forest=layouts.get('pose_forest',False),
        new_static_sram_bytes=0,source_bindings=bindings,elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','allocated_cases')},indent=2))


if __name__=='__main__':main()
