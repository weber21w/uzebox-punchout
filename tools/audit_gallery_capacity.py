"""Measure all currently verified pixel states against the Mode 1 ROM budget."""
import json
import struct
import zlib
from pathlib import Path
import compile_spi_fight_literal_spans as pols
from build_spi_fight_assets import reconstruct

ROOT=Path(__file__).resolve().parents[1]

def audit():
    unique=set();frames=[];reports=[]
    for path in sorted((ROOT/'build/fight-assets').glob('*/manifest.json')):
        folder=path.parent;report=json.loads(path.read_text())
        tiles=(folder/'background.dac.tiles').read_bytes()
        mapping=(folder/'background.map').read_bytes()
        bg=[bytes(tiles[mapping[(y//8)*30+x//8]*64+(y%8)*8+x%8] for x in range(240)) for y in range(224)]
        data=(folder/'fight.dac.pols').read_bytes()
        fields=pols.HEADER.unpack_from(data)
        before=len(unique)
        for i in range(fields[6]):
            entry=pols.DIRECTORY_ENTRY.unpack_from(data,fields[7]+i*pols.DIRECTORY_ENTRY.size)
            pixels=reconstruct(bg,data[entry[3]:entry[3]+entry[4]])
            frame=[]
            for ty in range(28):
                for tx in range(30):
                    tile=b''.join(row[tx*8:tx*8+8] for row in pixels[ty*8:ty*8+8])
                    unique.add(tile);frame.append(tile)
            frames.append(frame)
        reports.append({'opponent':report['opponent'],'states':fields[6],
                        'additional_tiles':len(unique)-before})
    ids={tile:i for i,tile in enumerate(sorted(unique))}
    maps=b''.join(struct.pack('<840H',*[ids[t] for t in frame]) for frame in frames)
    result={'scope':'six supported 8x8 profiles only; not a complete game corpus',
            'profiles':reports,'states':len(frames),'unique_dac_tiles':len(unique),
            'tile_bytes':64*len(unique),'uncompressed_map_bytes':len(maps),
            'standard_flash_bytes':65536,'bootloader_application_bytes':61440,
            'tile_data_alone_fits':64*len(unique)<=61440,
            'zlib_tiles_bytes_exploratory_only':len(zlib.compress(b''.join(sorted(unique)),9)),
            'zlib_maps_bytes_exploratory_only':len(zlib.compress(maps,9))}
    out=ROOT/'build/opponent-gallery';out.mkdir(exist_ok=True)
    (out/'capacity.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':audit()
