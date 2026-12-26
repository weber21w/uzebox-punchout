#!/usr/bin/env python3
"""Execute complete native-Mac fight fields against original PPU/OAM captures.

Uses the actual mixer, hidden seed, nine-byte commands, linked drawing routines
and physical lookup pages. Fixed normal Mac colors preserve the port's artwork.
This component test does not prove resident campaign allocation or tired/fade
palette selection. The reference raster supplies independent sync/audio timing.
"""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import random
import struct

from build_native_mac_video_probe import ANCHORS, build
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import resource
from probe_native_mac_overflow import enemy_colors
from roster_triplet_codec import build as encode
from test_triplet_video import Bus

ROOT=Path(__file__).resolve().parents[1]
SOURCE_FILES=('tools/test_native_mac_video.py','tools/build_native_mac_video_probe.py','tools/native_mac_video.py',
    'tools/native_mac_dual.py','tools/triplet_video.py','tools/roster_triplet_codec.py',
    'tools/native_port_palette.py','tools/native_fg_overdraw.py','tools/pose_avr_test_cpu.py','default/PUNCHOUT.UZE')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,required=True)
    p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--compiled',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--background-overdraw',action='store_true')
    p.add_argument('--port-palette',action='store_true',help='Keep the existing opponent atlas colors for original OAM pixels')
    p.add_argument('--collect-spi-rows',action='store_true',help='Export selected fields input rows without executing the raster')
    p.add_argument('--resident-codec',type=Path,help='Use one frozen match-wide exported codec instead of per-field encoding')
    p.add_argument('--resident-layout',type=Path,help='Read row records from a complete allocated fight image; only ring/crowd/command fixtures may be written')
    p.add_argument('--poses',nargs='+',type=int,default=[84,67,70,72,151,164,166])
    p.add_argument('--updates',nargs='+',type=int)
    p.add_argument('--physical-stack',action='store_true',help='Execute calls and local frames in AVR SRAM')
    p.add_argument('--row-dispatch',type=Path,help='Select rows from native glyph/OAM inputs instead of capture recipe indices')
    p.add_argument('--row-commands',type=Path,help='Execute tested AVR C command-building/skew code before the raster; requires row dispatch')
    p.add_argument('--glyph-catalog',type=Path,default=ROOT/'build/native-glyph-catalog-v39')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    source_bindings={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in SOURCE_FILES}
    for folder in (a.geometry,a.compiled):
        for filename in sorted(folder.glob('*.json')):
            source_bindings[str(filename.resolve())]=hashlib.sha256(filename.read_bytes()).hexdigest()
    if a.resident_codec:
        filename=a.resident_codec/'validation.json'
        source_bindings[str(filename.resolve())]=hashlib.sha256(filename.read_bytes()).hexdigest()
    dispatch=None
    if a.row_dispatch:
        from native_row_dispatch import Dispatch
        dispatch=Dispatch(a.row_dispatch,a.glyph_catalog)
        for filename in (a.row_dispatch/'validation.json',a.row_dispatch/'groups.json',a.row_dispatch/'plans.json',
                         a.row_dispatch/'state.so',a.glyph_catalog/'glyphs.bin',ROOT/'tools/native_row_dispatch.py'):
            source_bindings[str(filename.resolve())]=hashlib.sha256(filename.read_bytes()).hexdigest()
    assert not a.resident_layout or a.resident_codec
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete',runtime_integrated=False))+'\n')
    build(a.compiled,out)
    folder=a.capture.resolve();capture_path=folder/'contexts.json'
    data=json.loads(capture_path.read_text());case_path=Path(data['source_case']);case=json.loads(case_path.read_text())
    assert data['rom_sha256']==hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest()
    entry=(case_path.parent/case['entry_file']).read_bytes();height=entry[0x80]
    context_rows=json.loads((a.geometry/'contexts.json').read_text()) if dispatch is None else []
    contexts={c['context_index']:c['rows'] for c in context_rows if c['source']==str(capture_path)}
    geometry_recipes=json.loads((a.geometry/'recipes.json').read_text())
    recipes=json.loads((a.compiled/'recipes.json').read_text())
    functions=json.loads((a.geometry/'functions.json').read_text())
    compiled_functions=json.loads((a.compiled/'functions.json').read_text())
    assert functions==compiled_functions[:len(functions)]
    assert len(recipes)==len(geometry_recipes)
    for old,new in zip(recipes,geometry_recipes):
        assert old.get('original_entries',old['entries'])==new['entries']
    fragments=json.loads((a.geometry/'spi-rows.json').read_text())
    rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg)
    profiles=read_fight_profiles(rom.prg)
    colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[0].masked);blue=colors[0]
    palette=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[case['match']].masked)
    if a.port_palette:
        from native_port_palette import palette as port_palette
        palette=palette[:16]+port_palette(case['match'])
    assert blue==ANCHORS[0]
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    fight=resource(cartridge,case['match']);crowd=resource(cartridge,96+case['match'])
    programs={name:load(path) for name,path in (
        ('dual',out/'raster.elf'),('reference',ROOT/'build/triplet-video/triplet/raster.elf'))}
    flashes={'dual':(out/'raster.bin').read_bytes().ljust(65536,b'\0'),
        'reference':(ROOT/'build/triplet-video/triplet/raster.bin').read_bytes().ljust(65536,b'\0')}
    selected=[];seen=set()
    for field in data['fields']:
        c=data['contexts'][field['context_index']]
        if a.updates:
            wanted=field['update'] in a.updates
        else:
            wanted=c['pose'] in a.poses and c['pose'] not in seen
        if wanted:selected.append(field);seen.add(c['pose'])
    assert selected,'No requested fields captured'
    resident=None
    if a.resident_codec:
        manifest=json.loads((a.resident_codec/'validation.json').read_text())
        assert manifest['passed'] and manifest['semantic_tired']
        resident_case=next(v for v in manifest['cases'] if v['match']==case['match'])
        directory=a.resident_codec/f"fight-{case['match']:02}"
        for name,digest in resident_case['export_sha256'].items():
            assert hashlib.sha256((directory/name).read_bytes()).hexdigest()==digest
        resident_tables=(directory/'tables-normal.bin').read_bytes()
        resident_pool=(directory/'rows.bin').read_bytes()
        resident=[]
        for item in json.loads((directory/'records.json').read_text()):
            raw=bytes.fromhex(item['semantic_pixels']);start=next((i for i,v in enumerate(raw) if v!=blue),64)
            end=next((i+1 for i in range(63,-1,-1) if raw[i]!=blue),start)
            resident.append((raw[start:end],start,item))
    allocated_image=None;allocated_records={};command_front=0xF000;crowd_front=0xE000
    if a.resident_layout:
        files=[a.resident_layout/'validation.json',a.resident_layout/f'fight-{case["match"]:02}.bin',
            a.resident_layout/f'fight-{case["match"]:02}.json',a.resident_layout/f'rows-{case["match"]:02}.json']
        for filename in files:source_bindings[str(filename.resolve())]=hashlib.sha256(filename.read_bytes()).hexdigest()
        layout_manifest=json.loads(files[0].read_bytes());assert layout_manifest['passed']
        allocated_image=files[1].read_bytes();layout=json.loads(files[2].read_bytes())
        assert hashlib.sha256(allocated_image).hexdigest()==layout['sha256']==layout_manifest['cases'][case['match']]['sha256']
        assert allocated_image[31744:32512]==resident_tables
        command_front=layout['fixed_addresses']['command_front']-65536
        crowd_front=layout['fixed_addresses']['crowd_front']-65536
        for item in json.loads(files[3].read_text()):
            physical=item['normal'];record=allocated_image[physical:physical+22]
            assert physical//65536==(physical+21)//65536
            allocated_records[record]=physical
    command_cpu=None
    if a.row_commands:
        assert a.row_dispatch,'C commands require semantic row keys'
        from native_row_command_avr import CommandCPU
        command_cpu=CommandCPU(a.row_commands);source_bindings.update(command_cpu.bindings)
        path=ROOT/'tools/native_row_command_avr.py';source_bindings[str(path.resolve())]=hashlib.sha256(path.read_bytes()).hexdigest()
    results=[];collected=[]
    for field in selected:
        c=data['contexts'][field['context_index']];ppu=(folder/c['ppu_file']).read_bytes()
        assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
        scroll=field['display_scroll'];delta=176-scroll
        top=Renderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=entry[0x13]))
        bottom=Renderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=scroll))
        high=top.prime_high_latch(0);screen=[];fine=[]
        # The original keeps the top scroll until the sprite-zero split.
        # Applying Mac's moving scroll to rows80..93 exposes offscreen latch
        # tiles that are never visible there on the original machine.
        for y in range(224):
            renderer=top if y<=c['oam'][0]+1 else bottom
            pixels,high=renderer.background_line(y,high,c['bank'])
            screen.append(pixels);fine.append(renderer.background.scroll_x&7)
        background=[bytes(colors[v] for v in screen[y][8+fine[y]:232+fine[y]]) for y in range(80,224)]
        wide=any(any(v!=blue for v in row[208:224]) for row in background)
        fg={y:enemy_colors(rom,c,height,y,palette,screen[y][fine[y]:]) for y in range(80,224)}
        rows=contexts[field['context_index']] if dispatch is None else None
        spi_rows={};drawing={};expected=[];expected_rows={}
        selected_rows=dispatch.frame(ppu,c['oam'],height,c['low_fe'],c['bank'],case['match'],entry[0x13],scroll) if dispatch else None
        for y in range(80,224):
            pixels=bytearray(background[y-80])
            for x,color in fg[y].items():pixels[x-8]=color
            expected_rows[y]=bytes(pixels)
            expected+=list(bytes([blue])*8+pixels+bytes([blue])*8)+[0]
            rid=rows[y-81] if rows is not None and y>=81 else None
            geometry=geometry_recipes[rid] if rid is not None else None
            drawing[y]=recipes[rid] if rid is not None else None
            if selected_rows is not None:
                plan=selected_rows[y]
                geometry=dict(entries=plan['draws'],direct_ko=plan['direct_ko'],spi_follows_scroll=plan['spi_follows_scroll'],
                    spi=None if plan['spi'] is None else [dict(pixels=plan['spi']['pixels']),plan['spi']['x']])
                drawing[y]=dict(geometry,a_entry=plan['a_entry'],b_entry=plan['b_entry'])
            if geometry and geometry['spi']:
                assert not delta or geometry.get('spi_follows_scroll'),('Heavy row requires viewport-aware composition',field['update'],y,delta)
                index,x=geometry['spi']
                if geometry.get('spi_follows_scroll'):x+=delta
                token=index['pixels'] if selected_rows is not None else fragments[index]['pixels']
                row=bytes(t-256 if t>=256 else blue if not t else (1 if resident is not None or a.collect_spi_rows else 0,114,255,183,23)[t-1] for t in token)
                spi_rows[y]=(x,row)
            else:
                occupied=fg[y]
                x=max(24,min(min(occupied,default=88),151))
                assert not occupied or max(occupied)<x+64,('Foreground too wide',field['update'],y,occupied)
                if a.background_overdraw:
                    from native_fg_overdraw import covered_foreground
                    occupied,x,_,_=covered_foreground(rom,c,height,y,palette,screen[y][fine[y]:],
                        colors,occupied,x,geometry,compiled_functions if selected_rows is not None else functions,scroll)
                row=bytearray([blue])*64
                for position,color in occupied.items():row[position-x]=color
                spi_rows[y]=(x,bytes(row))
        if a.collect_spi_rows:
            collected.append(dict(update=field['update'],rows=[dict(y=y,x=x,semantic_pixels=row.hex()) for y,(x,row) in spi_rows.items()]))
            continue
        blank=bytes([blue])*64
        if resident is None:
            encoded,tables,codec=encode(fight,crowd,[blank,*[r for x,r in spi_rows.values()]],
                align_blue=True,private_first_colors=ANCHORS,
                fixed_phase_rows=[r for x,r in spi_rows.values() if x<26 or x>149])
        else:
            tables=tuple(resident_tables[i:i+256] for i in range(0,768,256));codec=resident_case['codec'];encoded={}
            for x,row in spi_rows.values():
                start=next((i for i,v in enumerate(row) if v!=blue),64)
                end=next((i+1 for i in range(63,-1,-1) if row[i]!=blue),start)
                found=[]
                for shape,left,item in resident:
                    phase=item['phase']+left-start
                    if shape==row[start:end] and 24<=x-phase<=151:
                        offset=item['normal_offset'];found.append((abs(phase),phase,resident_pool[offset:offset+22]))
                assert found,('Resident codec missing original row',field['update'],x,row.hex())
                _,phase,record=min(found);encoded[row]=(phase,record)
            encoded[blank]=(0,bytes([codec['blue_code']])*21+bytes([0]))
        assert tables[0][:len(ANCHORS)]==bytes(ANCHORS)
        # Opponent motion may expose stale pixels left of the default48..95
        # clear band, even without a wide referee. Both modes need an exact
        # erase constraint. The existing raster already accepts this cursor;
        # this diagnostic still derives it from original-PPU row fixtures.
        needed=set()
        for y in range(82,224):
            x,row=spi_rows[y];phase=encoded[row][0];left=x-8-phase
            for column in range(96):
                if not left<=column<left+64 and expected_rows[y-2][column]!=blue and expected_rows[y][column]==blue:
                    needed.add(column)
        clear_width=32 if wide else 48
        assert not needed or max(needed)-min(needed)<clear_width,('Erase band too narrow',field['update'],sorted(needed))
        clear_start=max(0,max(needed,default=95)-clear_width+1)
        clear_gap=208-(clear_start+32) if wide else 0
        source_pool={};image=bytearray(allocated_image) if allocated_image is not None else bytearray(131072);at=0x2000
        for row,(phase,record) in encoded.items():
            if allocated_image is not None:
                assert record in allocated_records,('Record absent from allocated image',field['update'],row.hex())
                source_pool[row]=allocated_records[record]
            else:image[at:at+22]=record;source_pool[row]=at;at+=22
        def op(y):
            x,row=spi_rows.get(y,(88,blank));phase=encoded[row][0]
            flags=x-24-phase
            assert 0<=flags<128,(y,flags)
            physical=source_pool[row]
            return (physical&65535).to_bytes(2,'little')+bytes((flags|((physical>>16)*128),))
        rng=random.Random(0x4699);audio_seed={}
        for name in programs['reference'][1]:
            if name.startswith('Apu'):audio_seed[name]=rng.randrange(256)
        outputs=[]
        for variant in ('reference','dual'):
            program,symbols=programs[variant];mem=bytearray(65536);spi=bytearray(image)
            if a.physical_stack:mem[0x5d]=255;mem[0x5e]=16
            def addr(name):return symbols[name]&65535
            def put(name,value,n=1):mem[addr(name):addr(name)+n]=value.to_bytes(n,'little')
            storage=addr('po_storage');workspace=addr('po_ring_lookup')
            put('po_enabled',1);put('po_blue',blue);put('po_epoch',77);put('sync_pulse',250)
            put('po_ring_palette',workspace>>8);put('po_ring_base',0,2);put('po_crowd_front',crowd_front,2)
            put('po_command_front',command_front,2);put('po_triplet_mutable',codec['mutable_start'])
            put('po_mac_color',0)
            mem[addr('po_mac_fade'):addr('po_mac_fade')+4]=bytes((114,183,23,255))
            mem[0x22]=0xb5;mem[0x25]=1
            for name,value in audio_seed.items():
                if name in symbols:put(name,value)
            mem[0x100:0x400]=b''.join(tables)
            profile_at=512+crowd[8]*32+3840
            upper=crowd[profile_at+320:profile_at+896]
            mem[workspace+64:workspace+256]=upper[:192];mem[workspace-192:workspace]=upper[192:384]
            mem[0x140:0x200]=upper[384:]
            mutable=codec['mutable_start']
            mem[storage+552:storage+588]=upper[384+mutable-64:384+mutable-64+36]
            mem[storage+588:storage+594]=bytes(tables[0][mutable+6*k] for k in range(6))
            spi[65536:65536+1280]=bytes([64])*1280
            spi[65536+crowd_front:65536+crowd_front+2560]=bytes([64])*2560
            blank_pointer=symbols['po_mac_row_0']//2
            semantic_commands={}
            if variant=='dual' and command_cpu:
                for y in range(79,232):
                    plan=drawing.get(y);flags=0;a_pc=b_pc=ax=bx=sx=physical=0;origin=0
                    if plan:
                        native_key=bytes.fromhex(selected_rows[y]['native_key'])
                        origin=native_key[5] if int.from_bytes(native_key[:2],'little') else native_key[6]
                        entries=plan['entries'];a_pc=symbols[plan['a_entry']]//2
                        ax=(entries[0][1]-origin*8)&255;flags|=2
                        if plan['b_entry']:
                            b_pc=symbols[plan['b_entry']]//2;bx=(entries[1][1]-origin*8)&255;flags|=4
                        if plan['spi']:
                            x,row=spi_rows[y];phase=encoded[row][0];physical=source_pool[row]
                            follows=bool(plan['spi_follows_scroll']);flags|=1|(16 if follows else 0)
                            sx=(x-phase-(delta if follows else 0)-origin*8)&255
                        if plan['direct_ko']:flags|=8
                    raw=struct.pack('<IIHH4B',physical,physical,a_pc,b_pc,ax,bx,sx,flags)
                    semantic_commands[y]=command_cpu.build(raw,blank_pointer,origin,scroll,0,op(y))
                    assert semantic_commands[y] is not None,('C command cannot represent row',field['update'],y)
            for index,y in enumerate([*range(81,232),80]):
                if variant=='reference':
                    spi[65536+command_front+index*3:65536+command_front+index*3+3]=op(y)
                    at=65536+command_front+512+index*3
                    spi[at:at+3]=struct.pack('<HB',blank_pointer,88)
                else:
                    previous=drawing.get(y-1);record=bytearray(op(y))
                    if previous:
                        entries=previous['entries']
                        a_pointer=symbols[previous['a_entry']]//2;a_x=entries[0][1]+delta
                        b_pointer=symbols[previous['b_entry']]//2 if previous['b_entry'] else blank_pointer
                        b_x=entries[1][1]+delta if previous['b_entry'] else 88
                        for fid,x in entries:
                            assert all(0<=x+dx+delta<224 for dx,color,lookup in compiled_functions[fid]['points'])
                    else:a_pointer=b_pointer=blank_pointer;a_x=b_x=88
                    record+=struct.pack('<HBHB',a_pointer,a_x,b_pointer,b_x)
                    if command_cpu:
                        computed=command_cpu.record(semantic_commands[y],semantic_commands[y-1])
                        assert computed==record,('AVR C command differs',field['update'],y,computed.hex(),record.hex())
                        record=computed
                    at=65536+command_front+index*9;spi[at:at+9]=record
            if allocated_image is not None:
                mutable=set(range(65536,65536+1280))|set(range(65536+crowd_front,65536+crowd_front+2560))|set(range(65536+command_front,65536+command_front+1368))
                assert all(i in mutable for i,(old,new) in enumerate(zip(allocated_image,spi)) if old!=new),('Fixture overwrote allocated assets',variant)
            # This flag selects the direct seven-row KO strip when present.
            direct=any(p['direct_ko'] for p in selected_rows.values()) if selected_rows is not None else any(geometry_recipes[r]['direct_ko'] for r in rows if r is not None)
            mem[addr('po_triplet_meta')+1]=0 if direct else 7
            mem[addr('po_triplet_meta')+2]=clear_start
            mem[0x4b]=clear_gap
            bus=Bus(spi,mem);video=[];sync=[];audio=[];pointer_alias_loads=[]
            def write(address,value,cycle):
                bus.write(address,value,cycle)
                if address==0x28:video.append((cycle,value))
                if address==0x25:sync.append((cycle,value&1))
            def instruction(pc,cycle,r,m):
                opcode,args,_,_=program[pc]
                if opcode=='sts' and int(args[0],0)==0xb3:audio.append((cycle+2,r[int(args[1][1:])]))
                if opcode in ('ld','ldd') and not args[1].startswith('-') and not args[1].endswith('+'):
                    pair={'X':26,'Y':28,'Z':30}[args[1][0]]
                    if int(args[0][1:]) in (pair,pair+1):pointer_alias_loads.append(pc)
            _,cycles,_,_,_=run(program,symbols['sub_video_realtime'],mem,0,77,addr('po_lines'),addr('po_epoch'),
                registers={i:0 for i in range(32)},preserved_registers=(),flash=flashes[variant],
                io_read=bus.read,io_write=write,instruction_hook=instruction,max_steps=500000,hardware_stack=a.physical_stack)
            assert len(video)==192*241,(variant,len(video))
            if variant=='dual':
                actual=[v for _,v in video[48*241:]]
                different=[(i//241+80,i%241,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
                assert not different,(field['update'],c['pose'],'Original body pixels',different[:20])
            outputs.append(dict(cycles=cycles,phase=[t for t,v in video],sync=sync,audio=audio))
            assert not pointer_alias_loads,('Raster reaches changed pointer-load semantics',variant,pointer_alias_loads)
        assert outputs[0]==outputs[1],('Field timing or audio changed',field['update'])
        item=dict(update=field['update'],pose=c['pose'],scroll=scroll,pixels=144*241,
            top_scroll=entry[0x13],sprite_zero_split_y=c['oam'][0],
            erase_band_start=clear_start,erase_band_gap=clear_gap,
            cycles=outputs[1]['cycles'],body_pixels_exact=True,video_sync_audio_timing_exact=True,
            codec=codec)
        results.append(item);print(json.dumps(item),flush=True)
    for name,digest in source_bindings.items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,('Source changed during raster test',name)
    if a.collect_spi_rows:
        report=dict(passed=True,component_only=True,runtime_integrated=False,raster_executed=False,
            match=case['match'],semantic_mac_black=1,port_foreground_palette=a.port_palette,background_overdraw=a.background_overdraw,source_capture_sha256=hashlib.sha256(capture_path.read_bytes()).hexdigest(),
            fields=collected,source_sha256=source_bindings)
        (out/'spi-rows.json').write_text(json.dumps(report)+'\n')
        print('COLLECTED',len(collected),'fields');return
    report=dict(passed=True,component_only=True,runtime_integrated=False,
        complete_raster_executed=True,normal_mac_palette_only=True,
        native_state_based_row_selection=dispatch is not None,capture_recipe_indices_used_for_selection=dispatch is None,
        row_lookup_executed_on_AVR=False,
        row_command_builder_executed_on_AVR=command_cpu is not None,
        row_command_records_byte_exact=command_cpu is not None,
        row_command_builds=command_cpu.builds if command_cpu else 0,
        row_command_pipeline_records=command_cpu.records if command_cpu else 0,
        row_command_maximum_call_clocks=command_cpu.maximum if command_cpu else 0,
        row_command_fixture_clocks=command_cpu.clocks if command_cpu else 0,
        foreground_window_origin_uses_live_pixels=True,erase_cursor_still_uses_pixel_oracle=True,
        pointer_alias_loads_executed=0,
        port_foreground_palette=a.port_palette,background_overdraw=a.background_overdraw,
        resident_codec=str(a.resident_codec.resolve()) if a.resident_codec else None,
        complete_allocated_image=str(a.resident_layout.resolve()) if a.resident_layout else None,
        physical_avr_stack=a.physical_stack,
        allocated_records_used=allocated_image is not None,
        upper_crowd_pixels_verified=False,campaign_layout_verified=False,cases=results,
        fields=len(results),source_capture_sha256=hashlib.sha256(capture_path.read_bytes()).hexdigest(),
        missing_requested_poses=sorted(set(a.poses)-seen) if not a.updates else [],
        source_sha256=source_bindings,
        executable_sha256=hashlib.sha256((out/'raster.elf').read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',len(results),'complete fields')


if __name__=='__main__':main()
