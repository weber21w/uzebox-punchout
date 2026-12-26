"""Decode the shipped prep stream and check post-link Mac row relocations."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from probe_128k_handoff_prep import prepare_graphics
from probe_128k_handoff_stream import ROOT,opening_mac,mac_row_ids
from resident_lz import unpack


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    args=parser.parse_args()
    cartridge=(args.build/'PORASTER.UZE').read_bytes()
    payload=cartridge[512+61440:]
    source=65536+struct.unpack_from('<H',payload,10)[0]
    length=struct.unpack_from('<H',payload,12)[0]
    decoded=bytearray()
    while len(decoded)<length:
        stored,literal=struct.unpack_from('<HB',payload,source)
        source+=3
        size=min(256,length-len(decoded))
        raw=payload[source:source+stored]
        assert literal in (0,1)
        assert stored==size if literal else 0<stored<=192
        decoded.extend(raw if literal else unpack(raw,size))
        source+=stored
    symbols={p[-1]:int(p[0],16) for line in (args.build/'symbols.txt').read_text().splitlines()
             if len(p:=line.split())>=3}
    original=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    graphics,_=prepare_graphics(original,11,2,selected_pose=34)
    assert decoded[:len(graphics)]==graphics
    at=len(graphics)
    for pose in (8,0):
        expected=opening_mac(original,11,pose)
        record=decoded[at:at+len(expected)]
        height=record[1]
        assert record[:2]==expected[:2] and record[2+2*height:]==expected[2+2*height:]
        words=[lo|(hi<<8) for lo,hi in zip(record[2:2+height],record[2+height:2+2*height])]
        assert words==[symbols[f'po_mac_row_{row}']//2 for row in mac_row_ids(height,pose)]
        at+=len(expected)
    assert at==len(decoded)==17406 and 28672+at<=46080
    assert 'handoff_mac_rows' not in symbols and 'handoff_hit_rows' not in symbols
    report=dict(passed=True,relocated_rows=122,decoded_prep_bytes=len(decoded),
        other_graphics_preserved=True,spi_limit=131072,
        cartridge_sha256=hashlib.sha256(cartridge).hexdigest())
    (args.build/'mac-relocation-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
