"""Upgrade locally generated v109 DAC assets from RGB332 to PORTC BBGGGRRR.

Token streams and geometry stay intact. This is idempotent and checks the old
palette before translating any bytes; new builds already use the right layout.
"""
import json
from pathlib import Path
import compile_spi_fight_literal_spans as p
from extract_palette_profiles import NES_RGB, rgb_to_uzebox332

def upgrade(root):
    convert=bytes(((v>>5)&7)|(((v>>2)&7)<<3)|((v&3)<<6) for v in range(256))
    for path in root.glob('*/manifest.json'):
        folder=path.parent
        palette=bytes(rgb_to_uzebox332(NES_RGB[c]) for c in (folder/'palette.nes.bin').read_bytes())
        old=(folder/'palette.dac.bin').read_bytes()
        if old!=palette:
            assert old.translate(convert)==palette,folder
            data=bytearray((folder/'fight.dac.pols').read_bytes())
            fields=p.HEADER.unpack_from(data)
            count,directory=fields[6:8]
            for index in range(count):
                entry=p.DIRECTORY_ENTRY.unpack_from(data,directory+index*p.DIRECTORY_ENTRY.size)
                offset,size=entry[3:5];end=offset+size
                while offset<end:
                    command=data[offset];offset+=1
                    if command&128:continue
                    for _ in range(command):
                        length=data[offset+1];offset+=2
                        data[offset:offset+length]=data[offset:offset+length].translate(convert)
                        offset+=length
                assert offset==end
            (folder/'fight.dac.pols').write_bytes(data)
            tile_path=folder/'background.dac.tiles'
            tile_path.write_bytes(tile_path.read_bytes().translate(convert))
            (folder/'palette.dac.bin').write_bytes(palette)
        report=json.loads(path.read_text());report['dac_layout']='BBGGGRRR'
        path.write_text(json.dumps(report,indent=2)+'\n')
        print(folder.name+': BBGGGRRR')

if __name__=='__main__':
    upgrade(Path(__file__).resolve().parents[1]/'build/fight-assets')
