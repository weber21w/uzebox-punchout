"""Decode the cartridge's cached strips and compare them with native RGB pixels."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from probe_128k_round_buffers import resource,ROOT
from probe_128k_handoff_prep import pose_pixels


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('build',type=Path)
    p.add_argument('--late-bout',action='store_true')
    p.add_argument('--shared',action='store_true',help='all 27 keys in one shared 10-KiB packet')
    args=p.parse_args()
    if args.shared:args.late_bout=True
    image=(args.build/'PORASTER.UZE').read_bytes()
    native=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    tail=0
    if args.late_bout:
        from neutral_bout_assets import pose_records,mac_packet
        tail=(0 if args.shared else 1536)+1024+len(mac_packet(native)[0])+len(pose_records(native)[1])
    end=len(image)-tail
    packet=image[end-(10240 if args.shared else 12288):end];extra=image[end:end+1536] if tail and not args.shared else b''
    fight,crowd=resource(native,11),resource(native,107)
    height=fight[12];poses=struct.unpack_from('<H',fight,10)[0]
    from resident_lz import unpack
    ring_at=struct.unpack_from('<I',fight,40)[0]-32768
    packed,blocks=struct.unpack_from('<HH',fight,ring_at)
    ring=unpack(fight[ring_at+4:ring_at+packed],blocks*256)
    background=crowd[512+poses*32:512+poses*32+3840]
    pixels0=[n for b in background for n in (b>>4,b&15)]
    profiles=512+poses*32+3840
    colors=crowd[16:16+crowd[11]]
    cursor=36*13*2;checked=0;ranges={}
    for pose in range(36):
        for top in range(31,44):
            address=struct.unpack_from('<H',packet,(pose*13+top-31)*2)[0]
            late_entry=args.late_bout and pose in (3,2) and top==31
            if not late_entry and (pose not in (0,1,33,34,35) or top not in (31,32,35,39,43)):
                assert address==0
                continue
            if args.shared:
                store=packet;pos=address-(101888&65535)
                assert 936<=pos<len(packet)
            elif late_entry:
                store=extra;pos=0 if pose==3 else 714
                assert address==((122880+pos)&65535)
            else:
                assert address==((101888+cursor)&65535)
                store=packet;pos=cursor
            start=pos;codes=bytearray(ring[3840:6400])
            for row in range(32):
                left=store[pos];pos+=1
                if left:
                    assert left+22<=80
                    codes[row*80+left:row*80+left+22]=store[pos:pos+22]
                    pos+=22
            if args.shared:
                assert start not in ranges or ranges[start]==pos
                ranges[start]=pos
            elif not late_entry:cursor=pos
            sprite=pose_pixels(fight,pose);pixels=pixels0[:]
            for row in range(32):
                y=row+48-top
                if not 0<=y<height:continue
                x=sprite[height*32+y]+24
                for col in range(64):
                    value=(sprite[y*32+col//2]>>(0 if col&1 else 4))&15
                    if value:pixels[row*240+x+col]=value
            profile=crowd[512+pose*32+((top+128)>>3)]
            table=crowd[profiles+profile*896+320:profiles+profile*896+896]
            assert all(code>=64 for code in codes)
            rgb=bytes(table[plane*192+code-64] for code in codes for plane in range(3))
            assert rgb==bytes(colors[index] for index in pixels),(pose,top)
            checked+=1
    if args.shared:
        assert len(ranges)==21
        for start,end in sorted(ranges.items()):assert start==cursor;cursor=end
    assert checked==(27 if args.late_bout else 25) and packet[cursor:]==bytes(len(packet)-cursor)
    if args.late_bout and not args.shared:assert extra[1428:]==bytes(len(extra)-1428)
    assert 101888+len(packet)<=114176
    assert image[0x199]==2 and not (args.build/'frames.dat').exists()
    report=dict(passed=True,entries=checked,rgb_pixels_compared=checked*7680,
                zero_directory_misses=36*13-checked,spi_address=101888,payload_bytes=len(packet)+len(extra),
                cartridge_sha256=hashlib.sha256(image).hexdigest())
    if args.shared:report.update(unique_strips=21,alias_keys=6,reclaimed_spi_bytes=3584)
    (args.build/'crowd-cache-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
