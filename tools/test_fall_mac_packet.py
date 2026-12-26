"""Check the actual cartridge's fall directory and linked Mac descriptor planes."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from resident_lz import unpack
from probe_128k_handoff_prep import pose_pixels
from probe_128k_pose_streams import pose_row_delta
from probe_128k_round_buffers import resource

from probe_128k_handoff_stream import ROOT,opening_mac,mac_row_ids


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('build',type=Path)
    p.add_argument('--packet-bytes',type=int,choices=(1536,2560),default=1536)
    p.add_argument('--tail-bytes',type=int,default=0)
    args=p.parse_args()
    image=(args.build/'PORASTER.UZE').read_bytes()
    end=len(image)-args.tail_bytes
    packet=image[end-args.packet_bytes:end]
    symbols={parts[-1]:int(parts[0],16) for line in (args.build/'symbols.txt').read_text().splitlines()
             if len(parts:=line.split())>=3}
    original=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    expected_poses=(0,8,10,11,14,15,16,17,18,19,20)
    cursor=84
    rows=0
    for pose in range(21):
        address,top,height=struct.unpack_from('<HBB',packet,pose*4)
        if pose not in expected_poses:
            assert address==top==height==0
            continue
        expected=opening_mac(original,11,pose)
        assert (top,height)==tuple(expected[:2])
        assert address==3992+cursor
        planes=packet[cursor:cursor+height*3]
        assert len(planes)==height*3 and planes[height*2:]==expected[2+height*2:]
        words=[a|(b<<8) for a,b in zip(planes[:height],planes[height:height*2])]
        assert words==[symbols[f'po_mac_row_{row}']//2 for row in mac_row_ids(height,pose)]
        cursor+=height*3;rows+=height
    assert packet[cursor:1536]==bytes(1536-cursor)
    assert 2048+1944==3992 and 3992+1536<=6656
    assert image[0x199]==2 and not (args.build/'frames.dat').exists()
    if args.packet_bytes==2560:
        at=1536;decoded=bytearray()
        while len(decoded)<3544:
            count=packet[at];at+=1
            size=min(256,3544-len(decoded));stored=size if count==255 else count
            data=packet[at:at+stored];at+=stored
            decoded.extend(data if count==255 else unpack(data,size))
        assert packet[at:]==bytes(len(packet)-at)
        fight=resource(original,11);height=fight[12];sprite=pose_pixels(fight,4)
        indexes,delta=pose_row_delta(pose_pixels(fight,34),sprite,height)
        expected=(bytes(indexes)+sprite[height*32:]+delta).ljust(3544,b'\0')
        assert bytes(decoded)==expected and 12416+len(decoded)<16384
        assert 3992+len(packet)<=6656
    report=dict(passed=True,poses=list(expected_poses),relocated_rows=rows,spi_address=3992,
        payload_bytes=args.packet_bytes,count_pose_decoded=args.packet_bytes==2560,
        other_pose_slots_preserved=True,
        cartridge_sha256=hashlib.sha256(image).hexdigest())
    (args.build/'fall-mac-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
