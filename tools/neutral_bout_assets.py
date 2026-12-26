"""Resident records for the aligned Sandman neutral-bout diagnostic.

All graphics come from the shipping cartridge. Slot retirement is enforced
by the controller; these records do not describe arbitrary player branches.
"""
import struct
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from probe_128k_pose_streams import pack_pose_blocks

LATE_MAC_ADDRESS=124416
LATE_POSE_ADDRESS=12416
METADATA_ADDRESS=24576
EXTRA_CROWD_ADDRESS=122880


def pose_records(cartridge):
    fight=resource(cartridge,11);height=fight[12]
    anchor=pose_pixels(fight,34)
    rows=[anchor[i:i+32] for i in range(0,height*32,32)]
    records=[]
    for pose in (3,2):
        raw=pose_pixels(fight,pose);indexes=[]
        for i in range(height):
            row=raw[i*32:i*32+32]
            if row not in rows:rows.append(row)
            indexes.append(rows.index(row))
        records.append(bytes(indexes)+raw[height*32:])
    assert len(rows)<=256
    pooled=(records[0]+b''.join(rows[height:])).ljust(3544,b'\0')
    assert len(pooled)==3544
    blocks=pack_pose_blocks(pooled)
    assert len(blocks)==14
    packed=b''.join(bytes((255 if n&32768 else len(b),))+b for b,n in blocks)
    packed=packed.ljust((len(packed)+511)//512*512,b'\0')
    assert len(packed)<=2048
    from resident_lz import unpack
    from compact_bout_intros import packed_length
    at=struct.unpack_from('<I',fight,44)[0]-32768;size=fight[20]*256
    common=unpack(fight[at:at+packed_length(fight[at:],size)],size)
    font=common[22096:22352]
    metadata=(records[1]+font).ljust(1024,b'\0')
    assert len(records[1])==280 and len(font)==256 and METADATA_ADDRESS+len(metadata)<27122
    return pooled,packed,metadata


def mac_packet(cartridge,symbols=None):
    from probe_128k_handoff_stream import opening_mac,mac_row_ids
    poses=(*range(46,66),67,*range(69,78))
    records={}
    for pose in poses:
        raw=opening_mac(cartridge,11,pose);h=raw[1]
        ids=mac_row_ids(h,pose)
        addresses=[symbols[f'po_mac_row_{row}']//2 for row in ids] if symbols else [raw[2+y]|raw[2+h+y]<<8 for y in range(h)]
        records[pose]=(raw[0],tuple(zip(addresses,raw[2+2*h:])))
    def contains(a,b):
        return next((i for i in range(len(a)-len(b)+1) if a[i:i+len(b)]==b),None)
    chains=list(dict.fromkeys(s for _,s in records.values()))
    chains=[s for s in chains if not any(s!=q and contains(q,s) is not None for q in chains)]
    while len(chains)>1:
        best=(0,0,1)
        for i,a in enumerate(chains):
            for j,b in enumerate(chains):
                if i==j:continue
                for n in range(min(len(a),len(b)),best[0],-1):
                    if a[-n:]==b[:n]:best=(n,i,j);break
        n,i,j=best
        merged=chains[i]+chains[j][n:]
        chains=[s for k,s in enumerate(chains) if k not in (i,j)]+[merged]
    rows=chains[0];stride=len(rows);data=bytearray(32*4)
    for pose,(origin,seq) in records.items():
        start=contains(rows,seq);assert start is not None
        struct.pack_into('<HBB',data,(pose-46)*4,(LATE_MAC_ADDRESS+128+start)&65535,origin,len(seq))
    data.extend(bytes(a&255 for a,_ in rows))
    data.extend(bytes(a>>8 for a,_ in rows))
    data.extend(bytes(origin for _,origin in rows))
    data.extend(bytes((-len(data))%512))
    assert len(data)<=6144 and LATE_MAC_ADDRESS+len(data)<=130560
    return bytes(data),stride,poses
