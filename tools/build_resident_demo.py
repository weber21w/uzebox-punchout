"""Pack a whole opponent plus ring/Mac tiles and animation maps into 128 KiB SPI.

Two 18,144-byte display buffers live below $9000; the entire opponent asset
file is resident above $9000. No SD access is needed during that opponent.
"""
import hashlib, json, struct
from pathlib import Path
from PIL import Image
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer, extract_background, rgb_image
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles, NES_RGB, rgb_to_uzebox332

ROOT=Path(__file__).resolve().parents[1]
WIDTH,HEIGHT=168,216
ASSET_BASE=0x9000
MAC_POSES=[0,1,14,16,18,0,15,17,19,1]

def dac_rgb(v): return ((v&7)*255//7, ((v>>3)&7)*255//7, (v>>6)*85)

def rect_for(maps, base):
    used=[i for i in range(567) if any(m[i]!=base[i] for m in maps)]
    xs=[i%21 for i in used]; ys=[i//21 for i in used]
    return min(xs),min(ys),max(xs)-min(xs)+1,max(ys)-min(ys)+1

def crop_map(m, rect):
    x,y,w,h=rect
    return [m[(y+dy)*21+x+dx] for dy in range(h) for dx in range(w)]

def build():
    src=ROOT/'default/gallery'; out=ROOT/'default/resident'; out.mkdir(exist_ok=True)
    source=json.loads((src/'manifest.json').read_text())
    rom=read_ines(ROOT/'assets/punchout.nes'); base=extract_background(rom.prg)
    joe_palette=read_fight_profiles(rom.prg)[0].masked
    blank=bytes([248])*256
    mac_images=[]
    left_ring=None
    for pose in MAC_POSES:
        bg,high=mac_background(rom,base,pose)
        _,pixels,_=Renderer(rom.chr_rom,bg).render(blank,5,high&31)
        full=rgb_image(pixels,joe_palette)
        if left_ring is None: left_ring=full.crop((24,0,48,216))
        mac_images.append(full.crop((48,0,216,216)))
    ring=mac_images[0].copy()
    blue=NES_RGB[joe_palette[0]]
    # Mac is background graphics in the NES game. Remove his central region
    # from the static ring, and retain it as transparent overlay tiles.
    ring.paste(blue,(30,128,138,216))
    mac_masks=[]
    for im in mac_images:
        mask=Image.new('L',(WIDTH,HEIGHT))
        for y in range(128,HEIGHT):
            for x in range(30,138):
                if im.getpixel((x,y))!=blue: mask.putpixel((x,y),255)
        mac_masks.append(mask)
    report={'format':'POR3','asset_base':ASSET_BASE,'framebuffer_bytes':18144,
            'spi_capacity':131072,'profiles':[],'source_sha256':hashlib.sha256((src/'manifest.json').read_bytes()).hexdigest()}
    previews=[]
    for profile in source['profiles']:
        data=(src/profile['file']).read_bytes(); bodies=[]; body_masks=[]; unique={}; sequence=[]
        for i,meta in enumerate(profile['poses']):
            record=data[512+i*18944:512+(i+1)*18944]
            pixels=bytes(v for b in record[512:18656] for v in (b>>4,b&15))
            pixels=bytes(WIDTH*28)+pixels[WIDTH*28:WIDTH*204]+bytes(WIDTH*12)
            if pixels not in unique:
                unique[pixels]=len(bodies)
                im=Image.frombytes('P',(WIDTH,HEIGHT),pixels)
                im.putpalette([c for v in record[:16] for c in dac_rgb(v)]+[0]*720)
                body=Image.new('RGB',(WIDTH,HEIGHT)); body.paste(im.convert('RGB'),(-20,0))
                mask=Image.frombytes('L',(WIDTH,HEIGHT),bytes(255 if v else 0 for v in pixels))
                shifted=Image.new('L',(WIDTH,HEIGHT)); shifted.paste(mask,(-20,0))
                scene=ring.copy();scene.paste(body,(0,0),shifted);bodies.append(scene);body_masks.append(shifted)
            sequence.append((unique[pixels],meta['duration_ticks']))
        # One fixed palette per opponent. Reserve index zero for transparency;
        # black remains an opaque color at a nonzero index for Mac's outline.
        samples=bodies+mac_images+[left_ring.resize((WIDTH,HEIGHT))]
        sheet=Image.new('RGB',(WIDTH,HEIGHT*len(samples)))
        for i,im in enumerate(samples): sheet.paste(im,(0,i*HEIGHT))
        q=sheet.quantize(colors=15,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
        raw_palette=q.getpalette()
        colors=[tuple(raw_palette[i:i+3]) for i in range(0,min(45,len(raw_palette)),3)]
        colors+=(15-len(colors))*[colors[0]]
        palette=[0]+[rgb_to_uzebox332(c) for c in colors]
        pal_image=Image.new('P',(1,1));pal_image.putpalette([c for rgb in colors for c in rgb]+list(colors[0])*(256-15))
        def indexed(im, mask=None):
            vals=im.quantize(palette=pal_image,dither=Image.Dither.NONE).tobytes()
            if mask is None: return bytes(v+1 for v in vals)
            return bytes(v+1 if a else 0 for v,a in zip(vals,mask.tobytes()))
        tiles=[bytes(32)];tile_ids={tiles[0]:0}
        def tilemap(pixels):
            result=[]
            for ty in range(27):
                for tx in range(21):
                    raw=bytes(pixels[(ty*8+y)*WIDTH+tx*8+x] for y in range(8) for x in range(8))
                    tile=bytes((raw[i]<<4)|raw[i+1] for i in range(0,64,2))
                    if tile not in tile_ids:tile_ids[tile]=len(tiles);tiles.append(tile)
                    result.append(tile_ids[tile])
            return result
        basemap=tilemap(indexed(ring))
        enemy_maps=[tilemap(indexed(im,mask)) for im,mask in zip(bodies,body_masks)]
        mac_maps=[tilemap(indexed(im,mask)) for im,mask in zip(mac_images,mac_masks)]
        er=rect_for(enemy_maps,[0]*567);mr=rect_for(mac_maps,[0]*567)
        assert er[2]*er[3]<=240 and mr[2]*mr[3]<=64,(profile['name'],er,mr)
        left_pixels=indexed(left_ring)
        left_rows=[];left_ids=[]
        for y in range(27):
            raw=left_pixels[y*8*24:(y+1)*8*24]
            packed=bytes((raw[i]<<4)|raw[i+1] for i in range(0,len(raw),2))
            if packed not in left_rows:left_rows.append(packed)
            left_ids.append(left_rows.index(packed))
        assert len(left_rows)<=10,len(left_rows)
        blob=bytearray(512)
        def append(data):
            offset=len(blob);blob.extend(data);return offset
        def words(values):return struct.pack('<'+'H'*len(values),*values)
        atlas=append(b''.join(tiles));bm=append(words(basemap))
        em=append(b''.join(words(crop_map(m,er)) for m in enemy_maps))
        mm=append(b''.join(words(crop_map(m,mr)) for m in mac_maps))
        sq=append(b''.join(struct.pack('<HBB',frame,ticks,0) for frame,ticks in sequence))
        left_offset=append(b''.join(left_rows))
        blob.extend(bytes((-len(blob))%512))
        assert ASSET_BASE+len(blob)<=131072,(profile['name'],len(blob))
        blob[:4]=b'POR3';struct.pack_into('<I',blob,4,len(blob));blob[8:24]=bytes(palette)
        struct.pack_into('<HHHBB',blob,24,len(sequence),len(bodies),len(tiles),len(mac_maps),0)
        blob[32:36]=bytes(er);blob[36:40]=bytes(mr)
        struct.pack_into('<IIIII',blob,40,atlas,bm,em,mm,sq)
        struct.pack_into('<I',blob,96,left_offset);blob[100]=len(left_rows);blob[101:128]=bytes(left_ids)
        name=profile['name'].encode('ascii')[:31];blob[64:64+len(name)]=name
        (out/profile['file']).write_bytes(blob)
        # Decode an actual packed scene for a useful preview and round trip.
        frames=[]
        for frame_index,(frame,_) in enumerate(sequence[:20]):
            mac=frame_index%len(mac_maps);pixels=[]
            for y in range(HEIGHT):
                for x in range(WIDTH):
                    pos=(y//8)*21+x//8; shift=4 if x%2==0 else 0
                    at=(y%8)*4+x%8//2
                    value=(tiles[enemy_maps[frame][pos]][at]>>shift)&15
                    overlay=(tiles[mac_maps[mac][pos]][at]>>shift)&15
                    background=(tiles[basemap[pos]][at]>>shift)&15
                    pixels.append(overlay or value or background)
            im=Image.frombytes('P',(WIDTH,HEIGHT),bytes(pixels))
            im.putpalette([c for v in palette for c in dac_rgb(v)]+[0]*720)
            left=Image.frombytes('P',(24,HEIGHT),left_pixels);left.putpalette(im.getpalette())
            full=Image.new('RGB',(192,HEIGHT));full.paste(left.convert('RGB'),(0,0));full.paste(im.convert('RGB'),(24,0))
            frames.append(full)
        frames[0].save(out/(Path(profile['file']).stem+'.png'))
        frames[0].save(out/(Path(profile['file']).stem+'.gif'),save_all=True,append_images=frames[1:],duration=160,loop=0)
        previews.append(frames[0])
        row={'name':profile['name'],'file':profile['file'],'bytes':len(blob),'spi_used':ASSET_BASE+len(blob),
             'left_rows':len(left_rows),'frames':len(bodies),'sequence_steps':len(sequence),'tiles':len(tiles),'enemy_rect':er,'mac_rect':mr,
             'sha256':hashlib.sha256(blob).hexdigest()}
        report['profiles'].append(row); print(row,flush=True)
    report['total_asset_bytes']=sum(p['bytes'] for p in report['profiles'])
    report['max_spi_used']=max(p['spi_used'] for p in report['profiles'])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    sheet=Image.new('RGB',(192*7,HEIGHT*2))
    for i,im in enumerate(previews):sheet.paste(im,(i%7*192,i//7*HEIGHT))
    sheet.save(out/'opponents.png')

if __name__=='__main__':build()
