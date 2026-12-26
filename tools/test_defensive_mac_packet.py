"""Compare every packaged defensive descriptor with native art and linked rows."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from defensive_mac_assets import POSES
from probe_128k_handoff_stream import ROOT,opening_mac,mac_row_ids


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('build',type=Path);args=p.parse_args()
    image=(args.build/'PORASTER.UZE').read_bytes();source=(args.build/'Playable.c').read_text()
    symbols={p[-1]:int(p[0],16) for line in (args.build/'symbols.txt').read_text().splitlines() if len(p:=line.split())>=3}
    fight_offset=int(re.search(r'^#define PACKED_FIGHT_OFFSET (\d+)',source,re.M)[1]);offset=fight_offset-1094
    spans=[tuple(map(int,pair)) for pair in re.findall(r'\{(\d+)UL,(\d+)\}',source.split('packed_spans[] PROGMEM=')[1].split(';',1)[0])]
    assert offset>=spans[0][1]
    cursor=offset
    for address,length in spans:
        if cursor<length:
            address+=cursor;assert cursor+1094<=length;break
        cursor-=length
    assert 65536<=address and address+1094<=101888
    packet=image[61952+spans[0][0]+offset:61952+spans[0][0]+offset+1094]
    native=(ROOT/'default/PUNCHOUT.UZE').read_bytes();cursor=32;rows=0
    assert packet[12:16]==bytes(4)
    for pose in POSES:
        record=opening_mac(native,11,pose);height=record[1]
        pointer,top,n=struct.unpack_from('<HBB',packet,(pose-5 if pose<10 else pose-77)*4)
        assert (pointer,top,n)==((address+cursor)&65535,record[0],height)
        plane=packet[cursor:cursor+height*2];cursor+=height*2
        assert [a|b<<8 for a,b in zip(plane[:height],plane[height:])]==[symbols[f'po_mac_row_{row}']//2 for row in mac_row_ids(height,pose)]
        count=(height*5+7)//8;bits=int.from_bytes(packet[cursor:cursor+count],'little');cursor+=count
        assert bytes(72+((bits>>(y*5))&31) for y in range(height))==record[2+2*height:]
        assert bits>>(height*5)==0;rows+=height
    assert cursor==len(packet)==1094 and rows==403
    assert image[0x199]==2 and not (args.build/'frames.dat').exists()
    report=dict(passed=True,native_poses=list(POSES),relocated_rows=rows,payload_bytes=len(packet),
                spi_address=address,outside_crowd_cache=True,origins_lossless=True,
                cartridge_sha256=hashlib.sha256(image).hexdigest())
    (args.build/'defensive-mac-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
