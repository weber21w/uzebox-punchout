"""Check native punch rows, banked reaction rows and opening-state payload."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from probe_128k_round_buffers import ROOT,resource
from probe_128k_handoff_stream import opening_mac,mac_row_ids
from probe_128k_handoff_prep import pose_pixels
from punching_assets import MAC_POSES, MAC_ADDRESS, selection_packet


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('build',type=Path);args=p.parse_args()
    image=(args.build/'PORASTER.UZE').read_bytes();payload=image[61952:]
    source=(args.build/'Playable.c').read_text()
    spans=[tuple(map(int,pair)) for pair in re.findall(r'\{(\d+)UL,(\d+)\}',source.split('packed_spans[] PROGMEM=')[1].split(';',1)[0])]
    start=spans[0][0];assert start==101888
    mac=payload[start+33888:start+33888+3456]
    assert payload[start+37472:start+37984]==selection_packet()
    entry=payload[start+7808:start+7808+0x494]
    assert entry==(ROOT/'build/128k-current/sandman-aligned-bout-reference/pre-update.bin').read_bytes()
    symbols={p[-1]:int(p[0],16) for line in (args.build/'symbols.txt').read_text().splitlines() if len(p:=line.split())>=3}
    native=(ROOT/'default/PUNCHOUT.UZE').read_bytes();fight=resource(native,11);h=fight[12]
    cursor=137*4;rows=0;seen={}
    for index in range(137):
        pointer,top,height=struct.unpack_from('<HBB',mac,index*4)
        if index not in set(MAC_POSES):assert pointer==top==height==0
    for pose in MAC_POSES:
        raw=opening_mac(native,11,pose);height=raw[1]
        pointer,top,n=struct.unpack_from('<HBB',mac,pose*4)
        assert (top,n)==(raw[0],height)
        if raw[1:] in seen:
            assert pointer==seen[raw[1:]];rows+=height;continue
        seen[raw[1:]]=pointer
        assert pointer==((MAC_ADDRESS+cursor)&65535)
        planes=mac[cursor:cursor+height*2];cursor+=height*2
        assert [a|b<<8 for a,b in zip(planes[:height],planes[height:])]==[symbols[f'po_mac_row_{row}']//2 for row in mac_row_ids(height,pose)]
        count=(height*5+7)//8;bits=int.from_bytes(mac[cursor:cursor+count],'little');cursor+=count
        assert bytes(72+((bits>>(y*5))&31) for y in range(height))==raw[2+2*height:]
        assert bits>>(height*5)==0;rows+=height
    assert cursor<=3456 and mac[cursor:]==bytes(3456-cursor)
    for index,pose in enumerate((7,8,26,4)):
        record=payload[start+39424+index*4900:start+39424+(index+1)*4900]
        sprite=pose_pixels(fight,pose)
        assert record[420:]==sprite[:4480]
        for y in range(140):
            address,flags=struct.unpack_from('<HB',record,y*3)
            assert address+(flags>>7)*65536==65536+index*4900+420+y*32
            assert flags&127==sprite[4480+y]
    from compact_crowd_cache import punch_packet
    ring=(ROOT/'build/128k-current/sandman-aligned-bout-reference/ring.bin').read_bytes()
    cache=punch_packet(native,ring)
    assert payload[start+27904:start+27904+len(cache)]==cache
    assert 46080+7693<=54016 and 54016+len(cache)<=60000
    table_address=int(re.search(r'#define PACKED_TABLE_ADDRESS (\d+)UL',source)[1])
    assert 60000+3456<=63584 and 64096<=65536 and 85136<table_address
    assert image[0x199]==2 and 'scene_read(109696UL,&core,sizeof core);' in source
    report=dict(passed=True,mac_poses=list(MAC_POSES),relocated_mac_rows=rows,mac_bytes=3456,
        opponent_poses=[4,7,8,26],opponent_rows=560,opponent_bytes=19600,
        opening_state_payload_bytes=len(entry),cartridge_sha256=hashlib.sha256(image).hexdigest())
    (args.build/'punching-assets-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
