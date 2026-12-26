"""Resident native left-body punch descriptors and split Sandman reaction 8."""
import struct
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from probe_128k_pose_streams import pose_row_delta

MAC_POSES=(0,1,2,3,4,8,9,12,13,23,24,25,26,27,28,29,30,31,32,45,82,85,86,87,88,89,90,91,92,93,94,95,96,98,*range(99,137))
MAC_ADDRESS=60000
POSE_ADDRESS=112128
TAIL_ADDRESS=122880
SHARED_BYTES=10240


def annotate_lifetimes(report,trace):
    """Derived labels only; never change the measured replay checks."""
    assert report.get('punching')
    report['retained_punch']['retired_at_update']=next(r['tick'] for r in trace if r['mac']==14)
    slots=report['neutral_bout_records'];slots.pop('pose4_retired_at_update',None)
    slots['pose4_last_required_update']=max(r['tick'] for r in trace if r['pose']==4)
    slots['pooled_pose_required_from_update']=next(r['tick'] for r in trace if r['pose']==3)
    report['lifetime_metadata_revision']=2


def mac_packet(cartridge,symbols=None):
    from probe_128k_handoff_stream import opening_mac,mac_row_ids
    data=bytearray(137*4); records={}
    for pose in MAC_POSES:
        record=opening_mac(cartridge,11,pose);top,height=record[:2]
        if record[1:] in records:
            struct.pack_into('<HBB',data,pose*4,records[record[1:]],top,height);continue
        records[record[1:]]=(MAC_ADDRESS+len(data))&65535
        struct.pack_into('<HBB',data,pose*4,(MAC_ADDRESS+len(data))&65535,top,height)
        planes=bytearray(record[2:2+height*2])
        if symbols is not None:
            for y,row in enumerate(mac_row_ids(height,pose)):
                word=symbols[f'po_mac_row_{row}']//2;planes[y]=word&255;planes[height+y]=word>>8
        data.extend(planes);bits=0
        for y,origin in enumerate(record[2+height*2:]):
            assert 72<=origin<104;bits|=(origin-72)<<(y*5)
        data.extend(bits.to_bytes((height*5+7)//8,'little'))
    assert len(data)<=3456
    return bytes(data).ljust(3456,b'\0')


def pose_record(cartridge):
    fight=resource(cartridge,11);height=fight[12];sprite=pose_pixels(fight,8)
    indexes,rows=pose_row_delta(pose_pixels(fight,34),sprite,height)
    assert height==140 and len(rows)==90*32
    commands=bytearray()
    for y,index in enumerate(indexes):
        if index<height:address=35840+index*32;bank=0
        else:
            n=index-height;address=POSE_ADDRESS+height*3+n*32 if n<50 else TAIL_ADDRESS+(n-50)*32;bank=1
        commands.extend(struct.pack('<HB',address&65535,sprite[height*32+y]|bank<<7))
    prefix=bytes(commands)+rows[:50*32];tail=rows[50*32:]
    assert len(prefix)==2020 and len(tail)==1280
    assert POSE_ADDRESS+len(prefix)<=114176 and TAIL_ADDRESS+len(tail)<=124416
    return prefix,tail


def selection_packet():
    data=bytearray()
    for action in range(4):
        for contact in range(3):
            for t in range(32):
                combo=contact==1
                if contact:
                    if action==0:p=1 if t>(5 if combo else 6) else 25 if t>2 else 95
                    elif action==1:p=2 if t>(4 if combo else 8) else 25 if t>(2 if combo else 4) else 45
                    else:p=(3 if action==2 else 4) if t>(9 if combo else 10) else (26 if action==2 else 28) if t>6 else 96 if t>4 else 25 if t>2 else 95 if action==2 else 45
                elif action==0:p=12 if t>18 else 23 if t>15 else 29 if t<3 else 1
                elif action==1:p=0 if t>20 else 24 if t>14 else 30 if t<3 else 2
                else:p=25 if t>19 else (13 if action==2 else 27) if t>16 else (26 if action==2 else 28) if t>14 else (31 if action==2 else 32) if t<3 else 3 if action==2 else 4
                data.append(p)
    frames=[(4,25),(12,85),(16,86),(31,85),(32,87),(33,88),(35,89),(38,90),(44,91),(63,92),(66,8),(68,9),(69,93),(70,94),(78,82)]
    data.extend(next(p for end,p in frames if 77-t<end) for t in range(78))
    data.extend(x&255 for x in [-2]*15+[-1]+[0]*2+[1]*3+[2]*4+[4]*4+[6]*4+[8]*5)
    return bytes(data).ljust(512,b'\0')


def head_record(cartridge):
    fight=resource(cartridge,11);h=fight[12];sprite=pose_pixels(fight,7)
    prefix,tail=pose_record(cartridge);other=pose_pixels(fight,8)
    lookup={}
    for y in range(h):
        lookup[other[y*32:y*32+32]]=struct.unpack_from('<HB',prefix,y*3)
        lookup[pose_pixels(fight,34)[y*32:y*32+32]]=(35840+y*32,0)
    commands=bytearray();rows=bytearray()
    for y in range(h):
        row=sprite[y*32:y*32+32]
        if row not in lookup:
            lookup[row]=((99328+420+len(rows))&65535,128);rows.extend(row)
        address,flags=lookup[row]
        commands.extend(struct.pack('<HB',address,sprite[h*32+y]|(flags&128)))
    assert len(rows)==65*32
    return (bytes(commands)+rows).ljust(2560,b'\0'),b''


def reaction_packets(cartridge):
    fight=resource(cartridge,11);out=bytearray()
    for pose in (7,8,26,4):
        sprite=pose_pixels(fight,pose);base=65536+len(out)
        out.extend(b''.join(struct.pack('<HB',(base+420+y*32)&65535,sprite[4480+y]|128) for y in range(140)))
        out.extend(sprite[:4480])
    assert len(out)==19600
    return bytes(out)
