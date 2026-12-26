"""Build a finite Mode 1 animation demo from the user's local Rev-A ROM.

Mac is expanded by bank 11's original background writer; Joe by $C890.
This curated pose loop is independent of the unfinished SPI video mode.
"""
import argparse
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from PIL import Image
from build_spi_fight_assets import (Renderer, read_ines, extract_background,
    read_headers, make_memory, read_fight_profiles, NES_RGB, rgb_to_uzebox332,
    rgb_image, validate_rev_a_signatures)
from extract_presentation_backgrounds import make_memory as ppu_memory, expect
from extract_live_fight_graphics_states import call_dispatch_routine

ROOT = Path(__file__).resolve().parents[1]

def mac_background(rom, base, pose):
    m = ppu_memory(rom.prg)
    m[0x8000:0xa000] = rom.prg[11*8192:12*8192]
    m.ppu[0x2000:0x2800] = base.nametables
    m[0x10] = 0x14  # Mac writes vertical tile columns (PPU increment 32).
    m[0x60], m[0x61] = 0x80, pose
    call_dispatch_routine(m, 0x8280)  # Resolve pose and destination.
    call_dispatch_routine(m, 0x8020)  # Original tile writer, including CHR bank.
    return replace(base, nametables=bytes(m.ppu[0x2000:0x2800])), m[0x69]

def build(rom_path, out):
    rom = read_ines(rom_path)
    validate_rev_a_signatures(rom.prg)
    expect(rom.prg, 0x8020, 11, 0x8000, bytes.fromhex('A2 00 86 60 A5 64 8D 06 20'), 'Mac tile writer')
    expect(rom.prg, 0x8280, 11, 0x8000, bytes.fromhex('A5 60 10 47 A5 61 30 0F'), 'Mac pose lookup')
    out.mkdir(parents=True, exist_ok=True)
    header = next(h for h in read_headers(rom.prg) if h.opponent == 'Glass Joe')
    palette = next(p.masked for p in read_fight_profiles(rom.prg) if p.name == 'Glass Joe')
    dac = [rgb_to_uzebox332(NES_RGB[c]) for c in palette]
    base = extract_background(rom.prg)
    # (Mac background pose, Joe full-pose selector, duration in 60 Hz frames).
    sequence = [(0,0,18),(1,2,18),(0,0,18),(1,2,18),
                (14,0,6),(16,4,9),(18,2,8),(0,0,24),
                (15,2,6),(17,4,9),(19,0,8),(1,2,24)]
    frames, maps, tiles, lookup = [], [], [], {}
    for mac, joe, duration in sequence:
        m = make_memory(rom.prg, header)
        m[0xa0], m[0xa1] = 0x80, joe
        call_dispatch_routine(m, 0xc890)
        # The profile's setup anchor is an entrance position. Stage Joe in
        # the ring for this standalone loop, preserving each pose's geometry.
        for i in range(3, 64):
            offset = 0x200 + i * 4
            if m[offset] < 224:
                m[offset] = (m[offset] + 48) & 255
                m[offset + 3] = (m[offset + 3] - 96) & 255
        bg, high = mac_background(rom, base, mac)
        _, frame, _ = Renderer(rom.chr_rom, bg).render(bytes(m[0x200:0x300]), m[0xa9]&31, high&31)
        frames.append(rgb_image(frame, palette))
        tilemap=[]
        for ty in range(28):
            for tx in range(30):
                tile=bytes(dac[p] for row in frame[ty*8:ty*8+8] for p in row[tx*8:tx*8+8])
                if tile not in lookup:
                    lookup[tile]=len(tiles); tiles.append(tile)
                tilemap.append(lookup[tile])
        maps.append(tilemap)
    # Each frame patches the common baseline, covering the union of changed
    # positions. Thus random access, restart, and repeated frames are safe.
    positions=[i for i in range(840) if len({m[i] for m in maps})>1]
    arrays=[('uint8_t','demo_tiles',list(b''.join(tiles))),
            ('uint16_t','demo_base',maps[0]),
            ('uint16_t','demo_positions',positions),
            ('uint16_t','demo_frames',[m[i] for m in maps for i in positions]),
            ('uint8_t','demo_durations',[s[2] for s in sequence])]
    source=['/* Generated locally from punchout.nes; do not hand edit. */',
            '#include <avr/pgmspace.h>', '#include <stdint.h>',
            f'#define DEMO_FRAME_COUNT {len(sequence)}',f'#define DEMO_PATCH_COUNT {len(positions)}']
    for ctype,name,data in arrays:
        source.append(f'const {ctype} {name}[] PROGMEM = {{')
        source.extend(','.join(str(v) for v in data[i:i+24])+',' for i in range(0,len(data),24))
        source.append('};')
    (out/'demo_assets.h').write_text('\n'.join(source)+'\n')
    # Round-trip every tiled image and every random-access patch.
    for frame,tilemap in zip(frames,maps):
        replay=maps[0].copy()
        for i in positions: replay[i]=tilemap[i]
        assert replay==tilemap
        for y in range(224):
            for x in range(240):
                assert tiles[replay[(y//8)*30+x//8]][(y%8)*8+x%8] == rgb_to_uzebox332(frame.getpixel((x,y)))
    frames[0].resize((720,672),Image.Resampling.NEAREST).save(out/'preview.png')
    frames[0].save(out/'animation.gif',save_all=True,append_images=frames[1:],
                   duration=[round(s[2]*1000/60) for s in sequence],loop=0,disposal=2)
    sheet=Image.new('RGB',(240*4,224*3))
    for i,frame in enumerate(frames): sheet.paste(frame,((i%4)*240,(i//4)*224))
    sheet.save(out/'poses.png')
    report={'rom_sha256':hashlib.sha256(rom_path.read_bytes()).hexdigest(),
            'sequence':sequence,'tiles':len(tiles),'patch_positions':len(positions),
            'asset_bytes':sum(len(a[2])*(2 if a[0]=='uint16_t' else 1) for a in arrays),
            'roundtrip':True,'limitations':['Scripted pose demo; no combat simulation or sound',
            'Curated Mac poses; timing is authored for this demo', 'Stock Mode 1; custom SPI renderer remains separate']}
    (out/'assets.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('rom',type=Path,nargs='?',default=ROOT/'assets/punchout.nes')
    p.add_argument('--out',type=Path,default=ROOT/'build/animation-demo')
    a=p.parse_args();build(a.rom,a.out)
