#!/usr/bin/env python3
"""Compile exact fixed background edge pixels into77-clock AVR A entries.

The model uses original CHR and audited fixed NT1 row10/palette2 values, not
captured frame IDs. All256 live viewports and four incoming banks have a
defined lookup. Locations are calibration, not a final whole-target link.
"""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from capture_native_display import unpack
from extract_chr_graphics import read_ines
from extract_palette_profiles import NES_RGB,rgb_to_uzebox332
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
FONT_BASE=0x7200
MAP_BASE=0xe800


def points(chr_rom,contrast,scroll,bank,fine):
    if not 160<=scroll<184:return ()
    tiles=(253,204) if scroll<168 else (204,205) if scroll<176 else (205,255)
    if scroll<176:bank=0 # The preceding fixed FD fetch selects high-FD bank0.
    tokens=[]
    for tile in tiles:
        at=bank*4096+tile*16+fine;lo,hi=chr_rom[at],chr_rom[at+8]
        tokens.extend(((lo>>(7-dx))&1)|(((hi>>(7-dx))&1)<<1) for dx in range(8))
    return tuple((x,{1:255,2:contrast,3:0}[value])
        for x,value in enumerate(tokens[(scroll&7):(scroll&7)+8]) if value)


def index(contrast,scroll,bank,fine):
    if not 160<=scroll<184:return None
    if scroll<176:return (contrast*16+scroll-160)*8+fine
    return 256+((contrast*4+bank)*8+scroll-176)*8+fine


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,default=ROOT/'build/native-roster-display-v54')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        bindings[str(path.resolve())]=actual;return raw
    capture=json.loads(bind(a.captures/'validation.json'));assert capture['passed'] and capture['original_ROM_executed'] and not capture['post_entry_repairs']
    for path,h in capture['source_bindings'].items():bind(Path(path),h)
    bind(ROOT/'assets/punchout.nes');chr_rom=read_ines(ROOT/'assets/punchout.nes').chr_rom
    for bank in range(4):
        for tile in (253,255):assert not any(chr_rom[bank*4096+tile*16:bank*4096+(tile+1)*16])
    contrasts=[];snapshots=0;fixed=None
    for match in range(14):
        colors=None
        for c in [c for c in capture['cases'] if c['match']==match]:
            path=a.captures/c['snapshot_file'];bind(path,c['sha256'])
            for snap in unpack(path):
                row=snap[1024+320:1024+352];attributes=snap[1024+976:1024+984]
                if fixed is None:fixed=(row,attributes)
                assert (row,attributes)==fixed and row==bytes([253]*22+[204,205]+[255]*8)
                assert ((attributes[5]>>6)&3)==2
                current=tuple(rgb_to_uzebox332(NES_RGB[v&63]) for v in snap[2312:2316])
                if colors is None:colors=current
                assert colors==current and current[1]==255 and current[2] in (95,103) and current[3]==0
                snapshots+=1
        contrasts.append(int(colors[2]==103))
    functions=[()];ids={():0};roots=[None]*768
    for color in (0,1):
        for scroll in range(160,184):
            for bank in (range(4) if scroll>=176 else (0,)):
                for fine in range(8):
                    row=points(chr_rom,(95,103)[color],scroll,bank,fine)
                    if row not in ids:ids[row]=len(functions);functions.append(row)
                    at=index(color,scroll,bank,fine);assert roots[at] is None;roots[at]=ids[row]
    assert all(v is not None for v in roots)
    code=['.section .native_edge_font,"ax",@progbits','.global po_native_edge_blank','po_native_edge_blank:']
    for fid,row in enumerate(functions):
        label=f'po_native_edge_draw_{fid}';code+=['.global '+label,label+':'];clocks=0
        contrast=next((c for x,c in row if c in (95,103)),None)
        if contrast is not None:code.append(f' ldi r21,{contrast}');clocks+=1
        for x,color in row:
            reg=3 if color==0 else 18 if color==255 else 21
            code.append(f' std Y+{x},r{reg}');clocks+=2
        code.append(f' rjmp .Ledge_delay_{77-clocks-2}')
    for delay in range(75,3,-1):
        code.append(f'.Ledge_delay_{delay}:')
        if delay>4:code.append(' nop')
        else:code.append(' ret')
    font=out/'font.s';font.write_text('\n'.join(code)+'\n')
    code=['.section .native_edge_map,"a",@progbits','.global po_native_edge_contrast','po_native_edge_contrast:',
        ' .byte '+','.join(map(str,contrasts)),'.global po_native_edge_roots','po_native_edge_roots:']
    code.extend(f' .word pm(po_native_edge_draw_{fid})' for fid in roots)
    table=out/'map.s';table.write_text('\n'.join(code)+'\n');lookup=ROOT/'src/NativeFightEdgeLookup.s'
    elf,binary=out/'edge.elf',out/'edge.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler-with-cpp',
        '-Wl,-e,PO_NativeFightEdge_Select',f'-Wl,--section-start=.native_edge_font={FONT_BASE:#x}',
        f'-Wl,--section-start=.native_edge_map={MAP_BASE:#x}',str(lookup),str(font),str(table),'-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0')
    font_end=max(at+op[2] for at,op in program.items() if FONT_BASE<=at<MAP_BASE)
    assert font_end<=0x8000 and MAP_BASE+1550<=61440
    solo=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/locations.json'));assert solo['bridge_base']+4<=FONT_BASE and solo['font_base']>=font_end
    pc=[symbols[f'po_native_edge_draw_{i}']//2 for i in range(len(functions))]
    assert all(0<v<16384 for v in pc)
    locations=dict(font_base=FONT_BASE,font_end=font_end,map_base=MAP_BASE,map_bytes=1550,
        blank=pc[0],contrasts=contrasts,roots=[pc[fid] for fid in roots])
    (out/'locations.json').write_text(json.dumps(locations,indent=2)+'\n');bind(out/'locations.json')
    (out/'functions.json').write_text(json.dumps([dict(pc=v,points=row) for v,row in zip(pc,functions)],indent=2)+'\n');bind(out/'functions.json')
    rng=random.Random(0x4697401);mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
    cases=maximum_lookup=draws=0
    for match in range(14):
        for scroll in range(256):
            for bank in range(4):
                for fine in range(8):
                    at=index(contrasts[match],scroll,bank,fine);expected=pc[0] if at is None else pc[roots[at]]
                    regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs)
                    regs.update({24:match,22:80+fine,20:scroll,18:bank});final={}
                    _,clocks,_,writes,_=run(program,symbols['PO_NativeFightEdge_Select'],mem,0,0,0,0,
                        registers=regs,registers_out=final,flash=flash,hardware_stack=True)
                    assert final[24]|final[25]<<8==expected and final[1]==0 and all(final[i]==v for i,v in saved.items())
                    assert set(writes)<={0x5d,0x5e} and mem[0x5d]|mem[0x5e]<<8==4351
                    maximum_lookup=max(maximum_lookup,clocks);cases+=1
        print('PASS exact edge lookup',match,cases,flush=True)
    for word,row in zip(pc,functions):
        for trial in range(4):
            mem=bytearray(rng.randbytes(65536));mem[0x5d:0x5f]=(4351).to_bytes(2,'little');target=0x900;before=bytes(mem)
            regs={i:rng.randrange(256) for i in range(32)};regs.update({1:0,3:0,18:255,16:134 if trial&1 else 0,28:target&255,29:target>>8})
            _,cycles,_,writes,_=run(program,word*2,mem,0,0,0,0,registers=regs,hardware_stack=True,
                preserved_registers=tuple(i for i in range(32) if i not in (21,26,27,30,31)))
            expected=bytearray(before[target:target+224]);addresses=set()
            for x,color in row:expected[x]=color;addresses.add(target+x)
            assert cycles==77 and mem[target:target+224]==expected
            assert set(writes)<=addresses|{0x5d,0x5e} and {at for at in writes if target<=at<target+224}==addresses
            draws+=1
    invalid=0
    for match,y,bank in ((14,80,0),(255,80,0),(0,79,0),(0,88,0),(0,255,0),(0,80,4),(0,80,255)):
        final={};run(program,symbols['PO_NativeFightEdge_Select'],mem,0,0,0,0,
            registers={24:match,22:y,20:175,18:bank},registers_out=final,flash=flash,hardware_stack=True)
        assert not(final[24]|final[25]<<8);invalid+=1
    for path in (Path(__file__),ROOT/'src/NativeFightEdge.h',lookup,font,table,elf,binary,
        ROOT/'tools/capture_native_display.py',ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/extract_palette_profiles.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,profiles=14,
        fixed_snapshot_audits=snapshots,all256_viewports=True,all4_banks=True,functions=len(functions),
        selector_cases=cases,invalid_selector_cases=invalid,draw_pixel_ABI_cases=draws,drawing_clocks=77,
        maximum_lookup_clocks=maximum_lookup,font_bytes=font_end-FONT_BASE,map_bytes=1550,
        original_CHR_and_fixed_NT1_pixels=True,normal_tired_underlays_preserved=True,
        assembly_saved_bytes=0,new_static_SRAM_bytes=0,new_SPI_allocation_bytes=0,
        final_font_relocation_verified=False,full_target_flash_fit_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(v,indent=2)+'\n')


if __name__=='__main__':main()
