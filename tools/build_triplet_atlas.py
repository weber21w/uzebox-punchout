"""Build fully resident, lossless all-pose fight images for the 128 KiB kernel.

These are intermediate assets, not a runnable or distributed cartridge.
Runtime integration, timed intros and complete bouts remain separate gates.
"""
import hashlib,json,struct,re
from pathlib import Path
from probe_128k_round_buffers import ROOT,resource
from probe_128k_handoff_prep import pose_pixels
from probe_128k_handoff_stream import table_ranges
from prototype_128k_fight import unpack_padded
from prototype_128k_roster_atlas import Layout,CAPACITY
from resident_lz import unpack
from pose_codec import pack
from build_crowd_assets import descriptors as decode_descriptors
from roster_triplet_codec import build as encode_rows
from triplet_crowd_codec import indexed_lut,inverse_lut

ABI={name:int(value) for name,value in re.findall(r'^#define PO_T3_(\w+) (\d+)UL$',(ROOT/'src/TripletAssets.h').read_text(),re.M)}


def overlap_pack(records):
    records=tuple(dict.fromkeys(records));chains={i:(r,{i:0}) for i,r in enumerate(records)}
    for overlap in range(21,0,-1):
        heads={}
        for i,(raw,_) in chains.items():heads.setdefault(raw[:overlap],[]).append(i)
        for i in list(chains):
            if i not in chains:continue
            raw,offsets=chains[i]
            j=next((j for j in heads.get(raw[-overlap:],[]) if j in chains and j!=i),None)
            if j is None:continue
            other,indices=chains.pop(j);shift=len(raw)-overlap
            offsets.update({k:at+shift for k,at in indices.items()});chains[i]=(raw+other[overlap:],offsets)
    pool=bytearray();locations={}
    for raw,offsets in chains.values():
        locations.update({records[i]:len(pool)+at for i,at in offsets.items()});pool+=raw
    assert all(pool[at:at+22]==record for record,at in locations.items())
    return bytes(pool),locations


def build(cartridge,match,out):
    fight=resource(cartridge,match);cw=resource(cartridge,96+match)
    poses,height=struct.unpack_from('<HB',fight,10);pixels=[pose_pixels(fight,p) for p in range(poses)]
    rows=[];origins=[]
    for body in pixels:
        rows.extend(bytes(fight[48+v] for x in body[y*32:y*32+32] for v in (x>>4,x&15)) for y in range(height))
        origins.extend(body[height*32:])
    common_at=struct.unpack_from('<I',fight,44)[0]-32768
    common=unpack_padded(fight[common_at:],fight[20]*256)
    rows.extend(bytes(fight[48+v] for x in common[19024+y*32:19056+y*32] for v in (x>>4,x&15)) for y in range(104))
    origins.extend([120]*96+[44]*8)
    encoded,tables,codec=encode_rows(fight,cw,rows,align_blue=True)
    crowd_lut,_=indexed_lut(fight,b''.join(tables));inverse,shift=inverse_lut(fight)
    pool,locations=overlap_pack(record for phase,record in encoded.values())
    ring_at=struct.unpack_from('<I',fight,40)[0]-32768
    size,blocks=struct.unpack_from('<HH',fight,ring_at)
    ring=unpack(fight[ring_at+4:ring_at+size],blocks*256)
    crowd=bytearray(cw[:struct.unpack_from('<I',cw,36)[0]])
    # Reconstruct the ready-row accelerators from the native poses at runtime.
    crowd[256:512]=bytes(256);struct.pack_into('<I',crowd,4,len(crowd))
    first_table=min(at for _,_,at in table_ranges(fight))//256*256
    vm=bytearray(fight[first_table:ring_at])
    layout=Layout()
    layout.place('common',common,address=0)
    layout.place('ring',ring,address=ABI['RING'])
    layout.place('crowd_front',size=2624,address=ABI['CROWD_FRONT'])
    layout.place('crowd_back',size=2624,address=ABI['CROWD_BACK'])
    layout.place('scanline_commands_front',size=1024,address=ABI['COMMAND_FRONT'])
    layout.place('scanline_commands_back',size=1024,address=ABI['COMMAND_BACK'])
    layout.place('header',size=512,address=ABI['HEADER'])
    font_at=layout.place('font_commands_and_layout',size=512,address=ABI['EXTRA'])
    table_at=layout.place('body_rgb_tables',b''.join(tables),address=ABI['RGB'])
    cache_at=layout.place('pose_command_cache',size=448,address=ABI['POSE_CACHE'])
    layout.place('crowd_index_lut',crowd_lut,address=ABI['INDEX_LUT'])
    # Allocate the largest contiguous workspace before small records. A
    # late first-fit cache can fail despite enough total free bytes (Tyson).
    layout.place('crowd_cache',size=8192,address=ABI['CROWD_CACHE'])
    crowd_at=layout.place('crowd_native',crowd,address=ABI['CROWD_NATIVE'])
    pool_at=layout.place('row_pool',pool,align=16)
    assert pool_at==ABI['ROW_POOL']
    commands=bytearray()
    for row,origin in zip(rows,origins):
        phase,record=encoded[row];address=pool_at+locations[record]
        assert address//65536==(address+21)//65536
        assert 0<=origin-phase<128
        commands.extend(struct.pack('<HB',address&65535,(origin-phase)|(address>>16)*128))
        restored=bytes(tables[k][code] for code in layout.image[address:address+21] for k in range(3))+bytes([layout.image[address+21]^fight[48]])
        canvas=bytearray([fight[48]])*192;expected=bytearray(canvas)
        canvas[64-phase:128-phase]=restored;expected[64:128]=row
        assert canvas==expected
    descriptors=bytearray();directory=bytearray()
    for pose in range(poses):
        pose_rows=commands[pose*height*3:(pose+1)*height*3]
        planes=[pose_rows[k::3] for k in range(3)]
        coded=b''.join(pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane))) for plane in planes)
        assert len(coded)<=448
        directory.extend(struct.pack('<HH',len(descriptors),len(coded)))
        descriptors.extend(coded)
    pose_at=layout.place('pose_descriptors',descriptors,align=16)
    extra=bytearray(512);extra[:104*3]=commands[poses*height*3:]
    layout.image[font_at:font_at+512]=extra
    vm_at=layout.place('vm_tables',vm,align=256)
    vm_directory=struct.unpack_from('<I',fight,28)[0]-32768
    for i in range(0,len(fight),6):
        lo,hi,page=struct.unpack_from('<HHH',fight,vm_directory+i)
        if not hi:break
        physical=page*8-32768-first_table+vm_at
        assert not physical%8
        struct.pack_into('<H',vm,vm_directory+i-first_table+4,physical//8)
    layout.image[vm_at:vm_at+len(vm)]=vm
    header=bytearray(fight[:512]);header[:4]=b'PFT3'
    struct.pack_into('<I',header,4,CAPACITY)
    struct.pack_into('<I',header,24,pool_at+locations[encoded[bytes([fight[48]])*64][1]])
    struct.pack_into('<I',header,28,vm_at+vm_directory-first_table)
    struct.pack_into('<I',header,32,pose_at)
    struct.pack_into('<I',header,36,font_at)
    struct.pack_into('<I',header,40,65536)
    struct.pack_into('<I',header,44,0)
    header[320:320+len(directory)]=directory
    # Pose selectors and the compact pose directory retain their native
    # positions. Layout fields follow the font commands in the extra page.
    struct.pack_into('<IIB',layout.image,font_at+312,crowd_at,table_at,codec['mutable_start'])
    struct.pack_into('<I',layout.image,font_at+321,cache_at)
    struct.pack_into('<I',layout.image,font_at+325,ABI['INDEX_LUT'])
    layout.image[font_at+329:font_at+393]=inverse
    layout.image[font_at+393]=shift
    layout.image[32768:33280]=header
    for pose in range(poses):
        offset,n=struct.unpack_from('<HH',layout.image,32768+320+pose*4)
        restored=decode_descriptors(layout.image[pose_at+offset:pose_at+offset+n],height)
        assert bytes(v for row in restored for v in row)==commands[pose*height*3:(pose+1)*height*3]
    for lo,hi,at in table_ranges(fight):
        relocated=vm_at+at-first_table
        assert layout.image[relocated:relocated+hi-lo]==fight[at:at+hi-lo]
    used=sum(r['bytes'] for r in layout.regions)
    report=dict(match=match,poses=poses,height=height,verified_rows=len(rows),
        unique_rows=len(encoded),row_pool_bytes=len(pool),raw_pose_command_bytes=poses*height*3,
        compressed_pose_command_bytes=len(descriptors),
        used_bytes=used,free_bytes=CAPACITY-used,capacity=CAPACITY,codec=codec,
        storage_verified=True,scanline_timing_verified=False,runtime_integrated=False,
        image_sha256=hashlib.sha256(layout.image).hexdigest(),
        regions=layout.regions,source_cartridge_sha256=hashlib.sha256(cartridge).hexdigest())
    (out/f'fight-{match:02}.bin').write_bytes(layout.image)
    (out/f'fight-{match:02}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('match','row_pool_bytes','raw_pose_command_bytes','used_bytes','free_bytes')}),flush=True)
    return report


def main():
    out=ROOT/'build/128k-triplet-atlas';out.mkdir(exist_ok=True)
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes();reports=[];failures=[]
    (out/'validation.json').write_text(json.dumps(dict(status='building',storage_verified=False))+'\n')
    for match in range(14):
        for suffix in ('.bin','.json'):(out/f'fight-{match:02}{suffix}').unlink(missing_ok=True)
        try:reports.append(build(cartridge,match,out))
        except AssertionError as error:
            failures.append(dict(match=match,error=str(error)));print(json.dumps(failures[-1]),flush=True)
    summary=dict(storage_verified=len(reports)==14,verified_matches=len(reports),failures=failures,
        verified_rows=sum(r['verified_rows'] for r in reports),runtime_integrated=False,
        scanline_timing_verified=False,whole_bout_pacing_verified=False,
        capacity=CAPACITY,worst_used_bytes=max(r['used_bytes'] for r in reports),
        minimum_free_bytes=min(r['free_bytes'] for r in reports),
        source_cartridge_sha256=hashlib.sha256(cartridge).hexdigest())
    (out/'validation.json').write_text(json.dumps(summary,indent=2)+'\n')
    assert not failures,failures


if __name__=='__main__':main()
