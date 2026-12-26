"""Validate packed gallery records and make a contact sheet of every pose."""
import hashlib,json,struct
from pathlib import Path
from PIL import Image
out=Path(__file__).resolve().parents[1]/'default/gallery'
manifest=json.loads((out/'manifest.json').read_text())
count=0
preview_frames=[]
for profile in manifest['profiles']:
    data=(out/profile['file']).read_bytes()
    assert data[:4]==b'POA1'
    assert struct.unpack_from('<HH',data,4)==(profile['frames'],18944)
    assert len(data)==512+profile['frames']*18944
    sheet=Image.new('RGB',(168*8,216*((profile['frames']+7)//8)))
    for i,pose in enumerate(profile['poses']):
        record=data[512+i*18944:512+(i+1)*18944]
        bitmap=record[512:18656]
        assert record[16]==pose['selector']
        assert hashlib.sha256(bitmap).hexdigest()==pose['bitmap_sha256']
        assert record[18]==pose['duration_ticks'] and 6<=record[18]<=30
        assert record[19:512]==bytes(493) and record[18656:]==bytes(288)
        pixels=bytes(p for b in bitmap for p in (b>>4,b&15))
        image=Image.frombytes('P',(168,216),pixels)
        image.putpalette([c for b in record[:16] for c in
                          ((b&7)*255//7,((b>>3)&7)*255//7,(b>>6)*85)]+[0]*720)
        sheet.paste(image.convert('RGB'),((i%8)*168,(i//8)*216))
        preview_frames.append(image.convert('RGB'))
        count+=1
    sheet.save(out/(Path(profile['file']).stem+'-poses.png'))
assert count==manifest['total_frames']
preview_frames[0].save(out/'gallery.gif',save_all=True,
                      append_images=preview_frames[1:],
                      duration=[round(p['duration_ticks']*1000/60) for profile in manifest['profiles'] for p in profile['poses']],loop=0)
print(count,'record hashes, lengths, palettes and packing checked')
