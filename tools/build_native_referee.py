#!/usr/bin/env python3
"""Compile every exact referee fine row and an immutable AVR LPM selector.

346 light rows draw in74 clocks with stable referee registers. The existing
3-clock A bridge keeps the complete drawing slot77 clocks.22 heavy rows name
the already allocated exact SPI source for each of the14 match images.
Locations are calibration only; final whole-target relocation is unproven.
"""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
FONT_BASE=0x9600
MAP_BASE=0xc000
BRIDGE_BASE=0x7e80
REGS={0:3,23:20,183:19,255:18}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-referee-ready-allocated-v75')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    for path in (a.layouts/'validation.json',ROOT/'build/native-referee-representation-audit-v74/validation.json'):
        v=json.loads(bind(path));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
    models=json.loads(bind(ROOT/'build/native-referee-representation-audit-v74/models.json'))
    assert len(models)==368 and {r['class_id'] for r in models}==set(range(169,215))
    functions=[];function_ids={};choices=[];heavy=[]
    for row in models:
        choice={k:row[k] for k in ('class_id','fine')}
        if row['exact_font_plus_bridge_fits']:
            points=tuple((x-row['left'],c) for x,c in row['points'])
            assert all(0<=x<64 and c in REGS for x,c in points) and 4+2*len(points)<=74
            if points not in function_ids:function_ids[points]=len(functions);functions.append(points)
            choice.update(function=function_ids[points],x=row['left'],span=row['span'],spi=0)
        else:
            choice.update(heavy=len(heavy),spi=1);heavy.append(row)
        choices.append(choice)
    assert len(heavy)==22
    groups=[];group=[];size=0
    for fid,points in enumerate(functions):
        n=2*len(points)+4
        if size+n>2800:groups.append(group);group=[];size=0
        group.append(fid);size+=n
    if group:groups.append(group)
    code=['.section .native_referee_font,"ax",@progbits','.global po_native_referee_font_start','po_native_referee_font_start:']
    for gid,group in enumerate(groups):
        for fid in group:
            points=functions[fid];label=f'po_native_referee_b_{fid}'
            code+=['.global '+label,label+':']
            code.extend(f' std Y+{x},r{REGS[c]}' for x,c in sorted(points,reverse=True))
            if len(points)==35:code.append(' ret')
            else:code.append(f' rjmp .Lref_delay_{gid}_{74-2*len(points)-2}')
        for delay in range(72,3,-1):
            code.append(f'.Lref_delay_{gid}_{delay}:');code.append(' nop' if delay>4 else ' ret')
    code += ['.global po_native_referee_font_end','po_native_referee_font_end:']
    font=out/'font.s';font.write_text('\n'.join(code)+'\n')
    code=['.section .native_referee_map,"a",@progbits','.global po_native_referee_roots','po_native_referee_roots:']
    for glyph in range(169,215):code.append(f' .word po_native_referee_vector_{glyph}')
    for glyph in range(169,215):
        code.append(f'po_native_referee_vector_{glyph}:')
        for c in [c for c in choices if c['class_id']==glyph]:
            if c['spi']:code += [f' .word {32768|c["heavy"]}', ' .byte 0,0']
            else:code += [f' .word pm(po_native_referee_b_{c["function"]})',f' .byte {c["x"]},{c["span"]}']
    code += ['.global po_native_referee_sources','po_native_referee_sources:'];sources=[]
    for match in range(14):
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));bind(a.layouts/f'fight-{match:02}.bin')
        rows=layout['referee_sources']['rows'];assert len(rows)==22
        for model,row in zip(heavy,rows):
            assert (row['class_id'],row['fine'])==(model['class_id'],model['fine'])
            assert 0<=row['record']<32768 and -128<=row['x']<=127
            code += [f' .word {row["record"]}',f' .byte {row["x"]&255}']
        sources.append(rows)
    table=out/'map.s';table.write_text('\n'.join(code)+'\n')
    lookup=ROOT/'src/NativeRefereeLookup.s';clip_source=ROOT/'src/NativeRefereeClip.s';elf,binary=out/'referee.elf',out/'referee.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler-with-cpp',
        '-Wl,-e,PO_NativeReferee_Select',f'-Wl,--section-start=.native_referee_font={FONT_BASE:#x}',
        f'-Wl,--section-start=.native_referee_map={MAP_BASE:#x}',f'-Wl,--section-start=.native_referee_bridge={BRIDGE_BASE:#x}',
        str(lookup),str(clip_source),str(font),str(table),'-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    font_end=max(at+op[2] for at,op in program.items() if FONT_BASE<=at<MAP_BASE)
    map_bytes=46*2+368*4+14*22*3
    assert font_end<=MAP_BASE and symbols['po_native_referee_roots']==MAP_BASE and MAP_BASE+map_bytes<=0xd000
    solo=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/locations.json'));assert solo['font_end']<=FONT_BASE
    edge=json.loads(bind(ROOT/'build/native-fight-edge-font-v74/locations.json'))
    assert edge['font_end']<=BRIDGE_BASE
    bridge=symbols['po_native_referee_a_0'];combined=program
    bridge_words=[symbols[f'po_native_referee_a_{n}']//2 for n in (0,1,2)]+[symbols['po_native_referee_a_generic']//2]
    bridge_end=max(at+op[2] for at,op in program.items() if BRIDGE_BASE<=at<0x8000)
    assert bridge_end<=0x8000 and font_end==symbols['po_native_referee_font_end']
    for c in choices:
        if not c['spi']:c['value']=symbols[f'po_native_referee_b_{c["function"]}']//2
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');rng=random.Random(0x4697601)
    selector_cases=invalid=draw_cases=maximum=0
    for match in range(14):
        for c in choices:
            regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved=dict(regs);final={}
            regs.update({24:c['class_id'],25:0,22:c['fine'],20:match,18:0,19:6});mem[0x5ff:0x606]=b'\xa5'*7
            _,clocks,_,writes,_=run(program,symbols['PO_NativeReferee_Select'],mem,0,0,0,0,
                registers=regs,registers_out=final,flash=flash,hardware_stack=True)
            if c['spi']:
                s=sources[match][c['heavy']];expected=struct.pack('<HbBB',s['record'],s['x'],64,1)
            else:expected=struct.pack('<HbBB',c['value'],c['x'],c['span'],0)
            assert final[24]==1 and mem[0x600:0x605]==expected,(match,c,mem[0x600:0x605],expected)
            assert final[1]==0 and all(final[r]==v for r,v in saved.items())
            assert mem[0x5ff]==mem[0x605]==165 and set(writes)<=set(range(0x600,0x605))|{0x5d,0x5e}
            maximum=max(maximum,clocks);selector_cases+=1
    for glyph,fine,match,pointer in ((0,0,0,0x600),(168,0,0,0x600),(215,0,0,0x600),(65535,0,0,0x600),
        (169,8,0,0x600),(169,255,0,0x600),(169,0,14,0x600),(169,0,255,0x600),(169,0,0,0)):
        mem[0x600:0x605]=b'\xa5'*5;final={}
        run(program,symbols['PO_NativeReferee_Select'],mem,0,0,0,0,registers={24:glyph&255,25:glyph>>8,22:fine,20:match,18:pointer&255,19:pointer>>8},
            registers_out=final,flash=flash,hardware_stack=True)
        assert not final[24] and mem[0x600:0x605]==b'\xa5'*5;invalid+=1
    for c,model in zip(choices,models):
        if c['spi']:continue
        for trial in range(4):
            mem=bytearray(rng.randbytes(65536));mem[0x5d:0x5f]=(4351).to_bytes(2,'little');target=0x900;before=bytes(mem)
            regs={r:rng.randrange(256) for r in range(32)}
            regs.update({1:0,3:0,4:target&255,5:target>>8,18:255,19:183,20:23,
                16:134 if trial&1 else 0,17:114 if trial<2 else rng.randrange(256),
                23:c['x'],24:c['value']&255,25:c['value']>>8,28:(target+c['x'])&255,29:(target+c['x'])>>8})
            _,clocks,_,writes,_=run(combined,bridge,mem,0,0,0,0,registers=regs,hardware_stack=True,
                preserved_registers=tuple(r for r in range(32) if r not in (21,26,27,30,31)))
            expected=bytearray(before[target:target+224]);addresses=set()
            for x,color in model['points']:expected[x]=color;addresses.add(target+x)
            assert clocks==77 and mem[target:target+224]==expected,(c,clocks)
            assert {at for at in writes if target<=at<target+224}==addresses and set(writes)<=addresses|{0x5d,0x5e}
            draw_cases+=1
    clip_cases=clip_draws=clip_invalid=clip_maximum=0
    for c,model in zip(choices,models):
        if c['spi']:continue
        for limit in range(65):
            raw=struct.pack('<HbBB',c['value'],c['x'],c['span'],0);mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
            mem[0x5ff:0x606]=b'\xa5'+raw+b'\xa5';final={};saved={r:rng.randrange(256) for r in (*range(2,18),28,29)}
            _,clocks,_,writes,_=run(program,symbols['PO_NativeReferee_Clip'],mem,0,0,0,0,
                registers={**saved,24:0,25:6,22:limit},registers_out=final,flash=flash,hardware_stack=True)
            skipped=sum(x-model['left']>=limit for x,_ in model['points'])
            expected=struct.pack('<HbBB',c['value']+skipped,c['x'],min(c['span'],limit),0)
            assert final[24]==skipped and mem[0x600:0x605]==expected,(c,limit,final[24],skipped)
            assert final[1]==0 and all(final[r]==v for r,v in saved.items())
            assert mem[0x5ff]==mem[0x605]==165 and set(writes)<=set(range(0x600,0x605))|{0x5d,0x5e}
            clip_maximum=max(clip_maximum,clocks);clip_cases+=1
            pc_out={};run(program,symbols['PO_NativeReferee_BridgePC'],mem,0,0,0,0,
                registers={24:skipped},registers_out=pc_out,hardware_stack=True)
            apc=pc_out[24]|pc_out[25]<<8;assert apc==bridge_words[min(skipped,3)]
            for tired in (0,1):
                mem=bytearray(rng.randbytes(65536));mem[0x5d:0x5f]=(4351).to_bytes(2,'little');target=0x900;before=bytes(mem)
                regs={r:rng.randrange(256) for r in range(32)}
                regs.update({1:0,3:0,4:target&255,5:target>>8,18:255,19:183,20:23,16:134 if tired else 0,17:114,
                    23:2*(skipped-3) if skipped>=3 else rng.randrange(256),24:(c['value']+skipped)&255,25:(c['value']+skipped)>>8,
                    28:(target+c['x'])&255,29:(target+c['x'])>>8})
                _,cycles,_,writes,_=run(program,apc*2,mem,0,0,0,0,registers=regs,hardware_stack=True,
                    preserved_registers=tuple(r for r in range(32) if r not in (21,26,27,30,31)))
                expected=bytearray(before[target:target+224]);addresses=set()
                for x,color in model['points']:
                    if x-model['left']<limit:expected[x]=color;addresses.add(target+x)
                assert cycles==77 and mem[target:target+224]==expected,(c,limit,skipped,cycles)
                assert {at for at in writes if target<=at<target+224}==addresses and set(writes)<=addresses|{0x5d,0x5e}
                clip_draws+=1
    example=next(c for c in choices if not c['spi'])
    for value,span,spi,limit,pointer in ((0,10,0,2,0x600),(FONT_BASE//2-1,10,0,2,0x600),(font_end//2,10,0,2,0x600),
        (example['value'],65,0,2,0x600),(example['value'],10,1,2,0x600),(example['value'],10,0,65,0x600),(example['value'],10,0,2,0)):
        raw=struct.pack('<HbBB',value,0,span,spi);mem[0x600:0x605]=raw;final={}
        run(program,symbols['PO_NativeReferee_Clip'],mem,0,0,0,0,registers={24:pointer&255,25:pointer>>8,22:limit},
            registers_out=final,flash=flash,hardware_stack=True)
        assert final[24]==255 and mem[0x600:0x605]==raw;clip_invalid+=1
    for skipped in (36,255):
        final={};run(program,symbols['PO_NativeReferee_BridgePC'],mem,0,0,0,0,registers={24:skipped},registers_out=final,hardware_stack=True)
        assert not(final[24]|final[25]<<8);clip_invalid+=1
    locations=dict(font_base=FONT_BASE,font_end=font_end,map_base=MAP_BASE,map_bytes=map_bytes,bridge_base=BRIDGE_BASE,
                   bridge_word=bridge//2,bridge_words=bridge_words,bridge_end=bridge_end,
                   classes=46,light_rows=346,heavy_rows=22)
    for name,v in (('choices.json',choices),('locations.json',locations),('functions.json',functions)):
        path=out/name;path.write_text(json.dumps(v,indent=2)+'\n');bind(path)
    for path in (Path(__file__),ROOT/'src/NativeReferee.h',lookup,clip_source,font,table,elf,binary,ROOT/'tools/avr_tools.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,classes=46,light_rows=346,heavy_rows=22,
        unique_font_functions=len(functions),font_bytes=font_end-FONT_BASE,map_bytes=map_bytes,selector_cases=selector_cases,
        invalid_selector_cases=invalid,maximum_selector_clocks=maximum,draw_pixel_ABI_cases=draw_cases,
        all_right_clip_limits=65,clip_lookup_cases=clip_cases,clip_draw_pixel_ABI_cases=clip_draws,
        invalid_clip_cases=clip_invalid,maximum_clip_lookup_clocks=clip_maximum,clip_bridge_bytes=bridge_end-BRIDGE_BASE,
        B_drawing_clocks=74,bridge_clocks=3,drawing_clocks=77,stable_referee_colors_independent_of_Mac=True,
        underlying_pixels_and_Y_preserved=True,actual_LPM_lookup=True,new_static_SRAM_bytes=0,new_SPI_bytes=0,
        final_font_relocation_verified=False,whole_target_flash_fit_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(v,indent=2)+'\n')
    print('PASS exact referee catalog',selector_cases,'ASM selections',draw_cases,'draws, font',font_end-FONT_BASE,'map',map_bytes,flush=True)


if __name__=='__main__':main()
