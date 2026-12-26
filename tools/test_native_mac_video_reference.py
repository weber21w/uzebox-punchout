#!/usr/bin/env python3
"""Check executed-ROM RAM and captured original-PPU fight pixels in FCEUX.

FCEUX's Lua frame return presents context n+1 after the completed-NMI sample n.
Its default NTSC screenshot crops eight scanlines. Both offsets are fixed for
the entire comparison; no per-image alignment or game-state repair is used.
"""
import argparse
from dataclasses import replace
import hashlib,json
from pathlib import Path
from PIL import Image
import fuzz_fight_states as f
from fuzz_mac_motion import configure_fields
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from probe_native_mac_overflow import enemy_colors

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,required=True);p.add_argument('--contexts',type=Path,required=True)
    a=p.parse_args();ref=a.reference.resolve();folder=a.contexts.resolve()
    report=json.loads((ref/'capture.json').read_text());data=json.loads((folder/'contexts.json').read_text())
    assert report['entry_sha256']==data['entry_sha256'] and report['input_sha256']==data['input_sha256']
    rom_path=ROOT/'assets/punchout.nes';assert report['rom_sha256']==hashlib.sha256(rom_path.read_bytes()).hexdigest()==data['rom_sha256']
    entry=(ref/'entry.bin').read_bytes();buttons=(ref/'inputs.bin').read_bytes();raw=(ref/'ram.bin').read_bytes()
    assert len(raw)==report['updates']*2048
    configure_fields(True,['-DPO_ROM_OPP_PATTERN=1']);n=f.NesFight(0,entry)
    for i in range(report['updates']):
        expected=n.frame(buttons[i]);actual=raw[i*2048:(i+1)*2048]
        bad=[name for name,addresses in f.PRIMARY.items() if any(expected[x]!=actual[x] for x in addresses)]
        assert not bad,('FCEUX update differs from ROM oracle',i+1,bad)
    rom=read_ines(rom_path);base=extract_background(rom.prg)
    colors=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in read_fight_profiles(rom.prg)[0].masked)
    images=[]
    for image_path in sorted(ref.glob('update-*.png')):
        update=int(image_path.stem.split('-')[1]);field=data['fields'][update]
        assert field['update']==update+1
        c=data['contexts'][field['context_index']];ppu=(folder/c['ppu_file']).read_bytes()
        assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
        top=Renderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=entry[0x13]))
        bottom=Renderer(rom.chr_rom,replace(base,nametables=ppu,scroll_x=field['display_scroll']))
        high=top.prime_high_latch(0);im=Image.open(image_path).convert('RGB');assert im.size==(256,224)
        first=[];count=0
        for y in range(224):
            renderer=top if y<=c['oam'][0]+1 else bottom
            tokens,high=renderer.background_line(y,high,c['bank']);fine=renderer.background.scroll_x&7
            if y<80:continue
            rgb=bytearray(colors[t] for t in tokens[8+fine:232+fine])
            for x,color in enemy_colors(rom,c,entry[0x80],y,colors,tokens[fine:]).items():rgb[x-8]=color
            for x,value in enumerate(rgb):
                actual=rgb_to_uzebox332(im.getpixel((x+16,y-8)))
                if actual!=value:
                    count+=1
                    if len(first)<12:first.append((x+16,y,value,actual))
        assert not count,(image_path.name,count,first)
        images.append(dict(screenshot=image_path.name,completed_update=update,visible_context_update=update+1,
            exact_body_pixels=144*224,sha256=hashlib.sha256(image_path.read_bytes()).hexdigest()))
    result=dict(passed=True,original_rom_executed=True,post_entry_repairs=False,
        matching_nmi_updates=report['updates'],checked_ram_fields=list(f.PRIMARY),images=images,
        exact_body_pixels=sum(i['exact_body_pixels'] for i in images),
        fixed_context_offset=1,fixed_ntsc_crop_y=8,sprite_zero_split_after_row=1,
        source_capture_sha256=hashlib.sha256((ref/'capture.json').read_bytes()).hexdigest(),
        source_contexts_sha256=hashlib.sha256((folder/'contexts.json').read_bytes()).hexdigest(),
        tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope='Original ROM reference validation; Uzebox runtime and campaign remain unverified')
    (ref/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',report['updates'],'NMI updates;',len(images),'screenshots;',result['exact_body_pixels'],'exact original body pixels')


if __name__=='__main__':main()
