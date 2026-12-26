#!/usr/bin/env python3
"""Compile exact generic solo Mac overlays and an immutable ASM lookup.

New B draws plus a 3-clock A tail-dispatch take exactly77 clocks. Existing
calibrated A draws remain unchanged. These fixed locations are calibration,
not a full-target flash allocation or final font relocation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import struct
import subprocess

from avr_tools import tool
from build_native_glyph_templates import shape
from compile_native_mac_rows import grouped_stores
from mac_row_compiler import _emit, factor_rows, compact_layout, trim_delay_ladders, rebalance_linker_relaxation
from pose_avr_test_cpu import load, run
from test_native_mac_composite_rows import program_for, REGS

ROOT=Path(__file__).resolve().parents[1]
FONT_BASE=0x8000
MAP_BASE=0xd000


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'build/native-fight-row-gaps-v70')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--steps',type=int,default=60)
    a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    source=json.loads(bind(a.source/'validation.json'));assert source['passed'] and source['audit_only']
    for path,h in source['source_bindings'].items():bind(Path(path),h)
    models=json.loads(bind(a.source/'pure-Mac-templates.json'))
    legacy=json.loads(bind(ROOT/'build/native-mac-spi-176-rows-v36/functions.json'))
    original=ROOT/'build/native-components-avr-v42/Playable.elf';bind(original);old_program,old_symbols=load(original)
    extension=ROOT/'build/native-extended-rows-v55/extension.elf';bind(extension);ext_program,ext_symbols=load(extension)
    extension_models=json.loads(bind(ROOT/'build/native-glyph-templates-v54/rows.json'))
    extension_rows={(r['class_id'],r['fine']):r for r in json.loads(bind(ROOT/'build/native-extended-rows-v55/new-programs.json'))}
    reused={}
    for i,row in enumerate(legacy):
        label=f'native_single_row_{i}'
        if label in old_symbols:
            sig,left=shape(row['points']);reused.setdefault(sig,(old_symbols[label]//2,left))
    for row in extension_models:
        sig,left=shape(row['points']);program=extension_rows[row['class_id'],row['fine']]
        pc,offset=program['draws'][0]
        # The template retains signed offsets; compiled A coordinates wrap
        # only when the live viewport conversion is performed.
        assert offset==row['left']&255
        reused.setdefault(sig,(pc,left-row['left']))
    functions=[];function_ids={};choices=[];reused_rows=0
    for row in models:
        sig,left=shape(row['points'])
        if sig in reused:
            pc,old_left=reused[sig];assert 0<pc<16384
            choice=dict(class_id=row['class_id'],fine=row['fine'],width=row['width'],
                pc=pc,x=(left-old_left)&255,dual=0);reused_rows+=1
        else:
            if sig not in function_ids:
                _,ops,clocks=program_for(sig);assert clocks<=74
                function_ids[sig]=len(functions)
                functions.append(dict(points=sig,ops=ops,minimum_clocks=clocks))
            choice=dict(class_id=row['class_id'],fine=row['fine'],width=row['width'],
                function=function_ids[sig],x=left,dual=1)
        choices.append(choice)
    (out/'functions.json').write_text(json.dumps(functions)+'\n');bind(out/'functions.json')
    ops=[tuple(op for op in f['ops'] if op.strip() not in ('nop','ret')) for f in functions]
    code,stats=_emit(grouped_stores(ops),(),row_cycles=74,extended=True)
    code=factor_rows(code,min_stores=3,max_steps=a.steps,protect_register_state=True)
    code=factor_rows(code,min_stores=2,max_steps=a.steps,helper_prefix='po_mac_pair_',
        call_bytes=2,call_cycles=8,protect_register_state=True)
    code=compact_layout(code,row_cycles=74,group_bytes=6800,center_ladders=True)
    code,trim=trim_delay_ladders(code)
    code,trim['post_trim_relaxation']=rebalance_linker_relaxation(code,row_cycles=74)
    code=[re.sub(r'po_mac_row_(\d+)',r'native_solo_b_\1',line).replace('po_mac_','native_solo_').replace('po_local_','native_solo_local_') for line in code]
    code=[line.replace('.section .text','.section .native_solo_font,"ax",@progbits') for line in code]
    # Empty po_mac_rows header has no data; retain no accidental shared name.
    code=[line.replace('po_mac_rows','native_solo_unused_rows') for line in code]
    font_source=out/'font.s';font_source.write_text('\n'.join(code)+'\n')
    by_class={}
    for c in choices:by_class.setdefault(c['class_id'],[]).append(c)
    vectors={};roots={};map_code=['.section .native_solo_map,"a",@progbits',
        '.global po_native_solo_classes','.set po_native_solo_classes,243',
        '.global po_native_solo_roots','po_native_solo_roots:']
    for gid,rows in sorted(by_class.items()):
        rows=sorted(rows,key=lambda r:r['fine']);assert [r['fine'] for r in rows]==list(range(8))
        vector=(rows[0]['width'],tuple((c.get('pc'),c.get('function'),c['x']) for c in rows))
        if vector not in vectors:vectors[vector]=f'native_solo_vector_{len(vectors)}'
        roots[gid]=vectors[vector]
    for gid in range(244):map_code.append(' .word '+roots.get(gid,'0'))
    for (width,records),label in vectors.items():
        map_code += [label+':',f' .byte {width}']
        for pc,function,x in records:
            map_code += [' .word '+(f'pm(native_solo_b_{function})' if function is not None else str(pc)),f' .byte {x}']
    map_source=out/'map.s';map_source.write_text('\n'.join(map_code)+'\n')
    lookup=ROOT/'src/NativeSoloMacLookup.s';bind(lookup)
    bridge_base=max(ext_program)+ext_program[max(ext_program)][2]
    assert bridge_base<32768-4 and bridge_base%2==0
    locations=[f'-Wl,--section-start=.native_solo_font={FONT_BASE:#x}',
        f'-Wl,--section-start=.native_solo_map={MAP_BASE:#x}',
        f'-Wl,--section-start=.native_solo_bridge={bridge_base:#x}']
    elf,binary=out/'solo.elf',out/'solo.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler-with-cpp',
        '-Wl,-e,PO_NativeSoloMac_Select',*locations,str(lookup),str(font_source),str(map_source),'-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    new_end=max(at+op[2] for at,op in program.items() if FONT_BASE<=at<MAP_BASE)
    assert FONT_BASE<new_end<=MAP_BASE
    assert symbols['po_native_solo_roots']==MAP_BASE
    map_bytes=488+len(vectors)*25;assert MAP_BASE+map_bytes<=61440
    for c in choices:
        if c['dual']:c['pc']=symbols[f'native_solo_b_{c["function"]}']//2
        assert (16384<=c['pc']<32768) if c['dual'] else (0<c['pc']<16384)
    (out/'choices.json').write_text(json.dumps(choices,indent=2)+'\n');bind(out/'choices.json')
    (out/'locations.json').write_text(json.dumps(dict(font_base=FONT_BASE,font_end=new_end,
        map_base=MAP_BASE,map_bytes=map_bytes,bridge_base=bridge_base,bridge_word=symbols['PO_NativeSoloMac_Entry']//2,
        classes=243,vectors=len(vectors)),indent=2)+'\n');bind(out/'locations.json')
    # Public C-ABI lookup uses actual linked LPM instructions and this flash.
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');rng=random.Random(0x4697101)
    lookup_cases=draw_cases=0;lookup_max=0;combined=dict(old_program);combined.update(ext_program);combined.update(program)
    for choice,model in zip(choices,models):
        assert (choice['class_id'],choice['fine'])==(model['class_id'],model['fine'])
        mem[0x5ff:0x606]=b'\xa5'*7;final={}
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs)
        regs.update({24:choice['class_id'],25:0,22:choice['fine'],20:0,21:6})
        _,clocks,_,writes,_=run(program,symbols['PO_NativeSoloMac_Select'],mem,0,0,0,0,
            registers=regs,registers_out=final,flash=flash,hardware_stack=True)
        assert final[24]==1 and final[1]==0 and all(final[i]==v for i,v in saved.items())
        assert mem[0x600:0x605]==struct.pack('<HBBB',choice['pc'],choice['x'],choice['width'],choice['dual'])
        assert mem[0x5ff]==mem[0x605]==165 and set(writes)<=set(range(0x20,0x60))|set(range(0x600,0x605))|set(range(0x1000,4352))
        lookup_cases+=1;lookup_max=max(lookup_max,clocks)
        for trial in range(4):
            m=bytearray(rng.randbytes(65536));m[0x5d:0x5f]=(4351).to_bytes(2,'little');target=0x900
            old=bytes(m);colors={r:rng.randrange(256) for r in REGS.values()}
            if trial<2:colors={r:(134 if trial and c==0 else c) for c,r in REGS.items()}
            regs={i:rng.randrange(256) for i in range(32)};regs.update(colors)
            regs.update({1:0,3:0,4:target&255,5:target>>8,28:(target+choice['x'])&255,29:(target+choice['x'])>>8})
            if choice['dual']:regs.update({24:choice['pc']&255,25:choice['pc']>>8,23:choice['x']})
            start=symbols['PO_NativeSoloMac_Entry'] if choice['dual'] else choice['pc']*2
            final={};touched=[]
            _,cycles,_,writes,_=run(combined,start,m,0,0,0,0,registers=regs,registers_out=final,hardware_stack=True,
                preserved_registers=tuple(i for i in range(32) if i not in (21,26,27,30,31)),
                instruction_hook=lambda at,*rest:touched.append(at))
            assert cycles==77,(choice,cycles)
            expected=bytearray(old[target:target+224]);addresses=set()
            for x,color,lookup_flag in model['points']:
                assert not lookup_flag;expected[x]=colors[REGS[color]];addresses.add(target+x)
            assert m[target:target+224]==expected and {at for at in writes if target<=at<target+224}==addresses,(choice,'pixels')
            assert all(at in addresses or 0x1000<=at<=4351 or at in (0x5d,0x5e) for at in writes),(choice,'write bounds')
            # Neither original calibrated entries nor the extension may run
            # into the unrelated old frontend that these overlays replace.
            assert all(at<0x6600 or 0x6600<=at<bridge_base+4 or FONT_BASE<=at<new_end for at in touched)
            draw_cases+=1
    invalid=0
    for glyph,fine,pointer in [(0,0,0x600),(244,0,0x600),(65535,0,0x600),(5,8,0x600),(5,0,0),
        *[(gid,0,0x600) for gid in range(1,244) if gid not in by_class]]:
        mem[0x600:0x605]=b'\xa5'*5;final={}
        run(program,symbols['PO_NativeSoloMac_Select'],mem,0,0,0,0,
            registers={24:glyph&255,25:glyph>>8,22:fine,20:pointer&255,21:pointer>>8},registers_out=final,flash=flash,hardware_stack=True)
        assert not final[24] and mem[0x600:0x605]==b'\xa5'*5;invalid+=1
    for path in (Path(__file__),font_source,map_source,elf,binary,ROOT/'src/NativeSoloMac.h',
        ROOT/'tools/compile_native_mac_rows.py',ROOT/'tools/mac_row_compiler.py',
        ROOT/'tools/build_native_glyph_templates.py',ROOT/'tools/test_native_mac_composite_rows.py',
        ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        classes=197,fine_rows=len(models),new_functions=len(functions),reused_rows=reused_rows,
        new_font_bytes=new_end-FONT_BASE,lookup_map_bytes=map_bytes,bridge_bytes=4,
        B_drawing_clocks=74,bridge_clocks=3,total_drawing_clocks=77,draw_pixel_ABI_cases=draw_cases,
        assembly_lookup_cases=lookup_cases,invalid_lookup_cases=invalid,maximum_lookup_clocks=lookup_max,
        actual_LPM_lookup=True,normal_tired_random_colors=True,arbitrary_underlying_pixels_preserved=True,
        new_SPI_allocation_bytes=0,new_static_SRAM_bytes=0,calibration_locations=True,
        final_font_relocation_verified=False,full_target_flash_fit_verified=False,
        compiler_plan=stats,delay_trim=trim,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS solo font',len(models),'rows,',draw_cases,'pixel/ABI cases; new bytes',new_end-FONT_BASE,
        'map bytes',map_bytes,'lookup max clocks',lookup_max,flush=True)


if __name__=='__main__':main()
