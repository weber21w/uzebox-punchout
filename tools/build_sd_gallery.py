"""Build an SD/SPI opponent gallery from persistent animation command states."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from PIL import Image, ImageDraw
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import make_memory, read_headers, call_dispatch_routine
from extract_live_fight_graphics_selector_maps import candidates_for_map
from extract_palette_profiles import read_fight_profiles, NES_RGB, rgb_to_uzebox332
from build_spi_fight_assets import validate_rev_a_signatures
from gallery_animation_states import animation_states

ROOT = Path(__file__).resolve().parents[1]
RECORD_SIZE = 18944

def compose(rom, m, anchor_bounds=None, y_wrap_bias=128):
    # Unwrap coordinates about the profile anchor, preserving OAM priority.
    pixels = {}
    height = m[0x80]
    for off in range(0x2fc, 0x20b, -4):
        y, tile, attr, x = m[off:off+4]
        if y >= 239:
            continue
        x = ((x-m[0xb0]+128)&255)-128
        y = ((y-m[0xb1]+y_wrap_bias)&255)-y_wrap_bias
        bank = m[0x69 if height == 16 and tile & 1 else 0xa9] & 31
        first = tile & 254 if height == 16 else tile
        for dy in range(height):
            sy = height-1-dy if attr & 128 else dy
            addr = bank*4096+(first+sy//8)*16+sy%8
            lo, hi = rom.chr_rom[addr], rom.chr_rom[addr+8]
            for dx in range(8):
                bit = dx if attr & 64 else 7-dx
                color = ((lo>>bit)&1) | (((hi>>bit)&1)<<1)
                if color:
                    pixels[x+dx, y+dy] = (attr&3)*4+color
    if not pixels:
        return Image.new('L', (168,216)), [0,0,0,0]
    xs, ys = zip(*pixels)
    bounds = [min(xs),min(ys),max(xs)+1,max(ys)+1]
    w,h = bounds[2]-bounds[0],bounds[3]-bounds[1]
    if w > 168 or h > 176:
        raise ValueError(f'pose exceeds gallery viewport: {bounds}')
    image = Image.new('L', (168,216))
    anchor = anchor_bounds or bounds
    ox,oy = (168-(anchor[2]-anchor[0]))//2-anchor[0], 28+(176-(anchor[3]-anchor[1]))//2-anchor[1]
    for (x,y),value in pixels.items(): image.putpixel((x+ox,y+oy),value)
    return image,bounds

def build(rom_path, out):
    rom=read_ines(rom_path); validate_rev_a_signatures(rom.prg)
    out.mkdir(parents=True,exist_ok=True)
    palettes={p.raw_match:p.masked for p in read_fight_profiles(rom.prg)}
    report={'scope':'Ordered animation command states with repeated poses; combat-dependent paths are not exhaustive',
            'rom_sha256':hashlib.sha256(rom_path.read_bytes()).hexdigest(),
            'record_size':RECORD_SIZE,'cache_frames':6,'profiles':[]}
    thumbs=[]
    for header in read_headers(rom.prg):
        if header.raw_match>=14: continue
        seed=make_memory(rom.prg,header)
        seed[0xa0]=128; seed[0xa1]=0; call_dispatch_routine(seed,0xc890)
        palette=[rgb_to_uzebox332(NES_RGB[c]) for c in palettes[header.raw_match][16:32]]
        palette[0]=0; palette[4]=255 # Transparent sprite entries are free for labels.
        records=[]; poses=[]; failed=[]; states=[]; audit=[]; covered=set(); prepared=[]
        candidates=candidates_for_map(rom.prg,header,0)
        for candidate in candidates:
            if candidate.a1 not in (0,2,4,6,8,10): continue
            m=bytearray(seed); m[0xa0]=128; m[0xa1]=candidate.a1
            try: call_dispatch_routine(m,0xc890,400000)
            except RuntimeError as exc:
                failed.append({'selector':candidate.a1,'reason':str(exc)}); continue
            states.append((m, {'selector': candidate.a1, 'family': candidate.family,
                              'source': 'initial', 'sprite_height':m[0x80],
                              'tile_step':m[0x81], 'chr_bank':m[0xa9]}))
        states.extend(animation_states(rom.prg, header, audit))
        for state_index, (m, metadata) in enumerate(states):
            # Bank 4's final uppercut transitions still require live combat
            # context. Visual review found broken OAM in these exact states.
            if header.body_bank == 4 and metadata['selector'] in (0x48,0x50):
                failed.append({**metadata,'reason':'Unresolved bank-4 uppercut transition; excluded after visual inspection'})
                continue
            try: im,bounds=compose(rom,m)
            except ValueError as exc:
                failed.append({**metadata,'reason':str(exc)}); continue
            covered.add(metadata['selector'])
            digest=hashlib.sha256(im.tobytes()).hexdigest()
            # Preserve returns to earlier poses and clip order. Only adjacent
            # identical images in the same move may be coalesced.
            duration=12
            if state_index+1<len(states):
                following=states[state_index+1][1]
                if 'dispatch' in metadata and following.get('frame_code')==metadata.get('frame_code'):
                    duration=following['dispatch']-metadata['dispatch']
            duration=max(6,min(30,duration))
            if prepared and prepared[-1][4]==digest and prepared[-1][1].get('frame_code')==metadata.get('frame_code'):
                prepared[-1][1]['duration_ticks']=min(30,prepared[-1][1]['duration_ticks']+duration)
                continue
            prepared.append((m,{**metadata,'duration_ticks':duration},im,bounds,digest))
        anchor=[min(p[3][0] for p in prepared),min(p[3][1] for p in prepared),
                max(p[3][2] for p in prepared),max(p[3][3] for p in prepared)]
        assert anchor[2]-anchor[0]<=168 and anchor[3]-anchor[1]<=176, (header.opponent,anchor)
        for m,metadata,_,bounds,_ in prepared:
            im,_=compose(rom,m,anchor)
            draw=ImageDraw.Draw(im)
            draw.fontmode='1'
            draw.text((3,3),header.opponent,fill=4)
            label=f'MOVE ${metadata["frame_code"]:02X}' if 'frame_code' in metadata else 'IDLE'
            draw.text((3,16),label,fill=4)
            draw.text((3,205),'START PAUSE  RIGHT NEXT',fill=4)
            values=im.tobytes()
            bitmap=bytes((values[i]<<4)|values[i+1] for i in range(0,len(values),2))
            record=bytearray(RECORD_SIZE); record[:16]=bytes(palette)
            record[16]=metadata['selector']; record[17]=int(metadata['family'][6])
            record[18]=metadata['duration_ticks']
            record[512:512+len(bitmap)]=bitmap
            assert len(bitmap)==18144
            records.append(record)
            poses.append({**metadata,'bounds':bounds,
                          'bitmap_sha256':hashlib.sha256(bitmap).hexdigest()})
            if len(records)==1:
                preview=im.convert('P'); preview.putpalette([c for v in palette for c in ((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85)]+[0]*720)
                thumbs.append(preview.convert('RGB'))
        file_header=bytearray(512); file_header[:4]=b'POA1'
        struct.pack_into('<HH',file_header,4,len(records),RECORD_SIZE)
        name=f'PO{header.raw_match:02d}.DAT'
        data=file_header+b''.join(records); (out/name).write_bytes(data)
        assert 6 <= len(records) <= 65535
        report['profiles'].append({'name':header.opponent,'file':name,'frames':len(records),'bytes':len(data),'poses':poses,'failed_slots':failed,
                                  'stream_audit':audit,
                                  'anchor_bounds':anchor,
                                  'covered_selectors':sorted(covered),
                                  'pending_selectors':[c.a1 for c in candidates if c.pose_ptr and c.a1 not in covered]})
        print(header.opponent,len(records),len(data),flush=True)
    report['total_frames']=sum(p['frames'] for p in report['profiles'])
    report['total_asset_bytes']=sum(p['bytes'] for p in report['profiles'])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    sheet=Image.new('RGB',(168*7,216*2))
    for i,im in enumerate(thumbs): sheet.paste(im,((i%7)*168,(i//7)*216))
    sheet.save(out/'opponents.png')
    print(report['total_frames'],'poses;',report['total_asset_bytes'],'SD bytes')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom',type=Path,default=ROOT/'assets/punchout.nes')
    parser.add_argument('--out',type=Path,default=ROOT/'default/gallery')
    args=parser.parse_args(); build(args.rom,args.out)
