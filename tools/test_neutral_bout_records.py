"""Check late native sprites, speech pixels and linked referee descriptors."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from resident_lz import unpack
from probe_128k_round_buffers import ROOT,resource
from probe_128k_handoff_prep import pose_pixels
from probe_128k_handoff_stream import opening_mac,mac_row_ids
from neutral_bout_assets import pose_records,mac_packet


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('build',type=Path);p.add_argument('--shared',action='store_true');args=p.parse_args()
    image=(args.build/'PORASTER.UZE').read_bytes();native=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    raw,packed,metadata=pose_records(native);mp,stride,poses=mac_packet(native)
    skip=0 if args.shared else 1536
    tail=skip+1024+len(mp)+len(packed);data=image[-tail:]
    assert data[skip:skip+1024]==metadata
    encoded=data[skip+1024+len(mp):];decoded=bytearray();at=0
    while len(decoded)<3544:
        count=encoded[at];at+=1;size=min(256,3544-len(decoded));stored=size if count==255 else count
        block=encoded[at:at+stored];at+=stored
        decoded.extend(block if count==255 else unpack(block,size))
    assert encoded[at:]==bytes(len(encoded)-at) and decoded==raw
    fight=resource(native,11);h=fight[12];anchor=pose_pixels(fight,34)
    for pose,record in ((3,decoded),(2,metadata)):
        pixels=bytearray()
        for index in record[:h]:
            pixels.extend(anchor[index*32:index*32+32] if index<h else decoded[2*h+(index-h)*32:2*h+(index-h+1)*32])
        pixels.extend(record[h:2*h]);assert pixels==pose_pixels(fight,pose)
    packet=data[skip+1024:skip+1024+len(mp)]
    symbols={p[-1]:int(p[0],16) for line in (args.build/'symbols.txt').read_text().splitlines() if len(p:=line.split())>=3}
    rows=0
    for pose in range(46,78):
        pointer,top,height=struct.unpack_from('<HBB',packet,(pose-46)*4)
        if pose not in poses:
            assert pointer==top==height==0;continue
        original=opening_mac(native,11,pose);assert (top,height)==tuple(original[:2])
        start=pointer-58880;assert 128<=start and start+height<=128+stride
        planes=[packet[start+c*stride:start+c*stride+height] for c in range(3)]
        words=[lo|hi<<8 for lo,hi in zip(*planes[:2])]
        assert words==[symbols[f'po_mac_row_{row}']//2 for row in mac_row_ids(height,pose)]
        assert planes[2]==original[2+2*height:];rows+=height
    assert packet[128+stride*3:]==bytes(len(packet)-128-stride*3)
    assert image[0x199]==2 and not (args.build/'frames.dat').exists()
    report=dict(passed=True,native_opponent_poses=[3,2],opponent_rows=2*h,
                referee_poses=len(poses),relocated_referee_rows=rows,shared_plane_stride=stride,
                native_speech_bytes=256,pooled_pose_bytes=3544,
                cartridge_sha256=hashlib.sha256(image).hexdigest())
    (args.build/'neutral-records-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
