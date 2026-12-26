"""Budget all fourteen complete fight atlases; verify every stored native row.

Storage proof only: this is not an executable cartridge or a scanline timing
claim. The shipping UZE and verified Sandman download are never modified.
"""
import hashlib
import json
from pathlib import Path
import struct
from collections import Counter

from probe_128k_round_buffers import ROOT, resource
from probe_128k_handoff_prep import pose_pixels
from prototype_128k_fight import unpack_padded
from resident_lz import unpack
from pose_codec import pack
from roster_row_codec import choose_palettes, encode, decode, rgb_lookup
from probe_128k_handoff_stream import table_ranges

CAPACITY = 131072


class Layout:
    def __init__(self):
        self.image = bytearray(CAPACITY)
        self.regions = []

    def place(self, name, data=None, size=None, address=None, align=1):
        n = len(data) if data is not None else size
        if address is None:
            address = 0
            for r in sorted(self.regions, key=lambda r:r['address']):
                address = (address+align-1)//align*align
                if address+n <= r['address']:
                    break
                address = max(address,r['address']+r['bytes'])
            address = (address+align-1)//align*align
        assert 0 <= address and address+n <= CAPACITY, (name,address,n)
        assert all(address+n <= r['address'] or address >= r['address']+r['bytes'] for r in self.regions), name
        self.regions.append(dict(name=name,address=address,bytes=n))
        if data is not None:
            self.image[address:address+n] = data
        return address


def build(cartridge, match, out):
    fight = resource(cartridge,match)
    poses,height = struct.unpack_from('<HB',fight,10)
    pixels = [pose_pixels(fight,p) for p in range(poses)]
    rows = list(dict.fromkeys(b[y*32:y*32+32] for b in pixels for y in range(height)))
    palettes = choose_palettes(rows)
    records = {row:encode(row,palettes) for row in rows}
    assert all(decode(records[row],palettes)==row for row in rows)
    for palette in palettes:
        lookup = rgb_lookup(palette,fight[48:64])
        for byte in range(256):
            assert bytes(lookup[(byte << shift)&255] for shift in (0,2,4,6)) == bytes(fight[48+palette[(byte>>shift)&3]] for shift in (6,4,2,0))

    common_at = struct.unpack_from('<I',fight,44)[0]-32768
    common = unpack_padded(fight[common_at:],fight[20]*256)
    ring_at = struct.unpack_from('<I',fight,40)[0]-32768
    ring_bytes,ring_blocks = struct.unpack_from('<HH',fight,ring_at)
    ring = unpack(fight[ring_at+4:ring_at+ring_bytes],ring_blocks*256)
    crowd = resource(cartridge,96+match)
    assert crowd[8]==poses and crowd[9]==height
    # The native crowd resource's size header includes only its used prefix.
    crowd_size = struct.unpack_from('<I',crowd,4)[0]
    crowd_base = struct.unpack_from('<I',crowd,36)[0]
    crowd = crowd[:crowd_base]  # Ready-row accelerators are rebuilt from the new atlas.
    first_table = min(at for _,_,at in table_ranges(fight))//256*256
    vm = fight[first_table:common_at]
    # Exclude compressed ring data: VM tables end at the original ring header.
    vm = fight[first_table:ring_at]

    layout = Layout()
    layout.place('common',common,address=0)
    layout.place('ring',ring,address=65536)
    layout.place('crowd_front',size=2624,address=122880)
    layout.place('crowd_back',size=2624,address=125504)
    layout.place('scanline_commands',size=152*6,address=128128)
    layout.place('header',fight[:512],address=32768)
    addresses = {}
    for row,record in records.items():
        address = layout.place('row-'+str(len(addresses)),record)
        assert address//65536 == (address+len(record)-1)//65536
        addresses[row] = address

    descriptors = bytearray();directory = bytearray()
    verified_rows = 0
    for body in pixels:
        commands = bytearray()
        for y in range(height):
            row=body[y*32:y*32+32];address=addresses[row]
            commands.extend(struct.pack('<HB',address&65535,body[height*32+y]|(address>>16)*128))
            assert decode(bytes(layout.image[address:address+len(records[row])]),palettes)==row
            verified_rows += 1
        planes = [commands[c::3] for c in range(3)]
        coded = b''.join(pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane))) for plane in planes)
        assert len(coded)<=448
        directory.extend(struct.pack('<HH',len(descriptors),len(coded)))
        descriptors.extend(coded)
    layout.place('pose_descriptors',descriptors,align=256)
    layout.place('pose_directory',directory,align=16)
    layout.place('vm_tables',vm,align=256)
    layout.place('crowd_native',crowd,align=256)
    layout.place('crowd_cache',size=8192,align=256)
    layout.place('virtual_read_cache',size=8*260,align=256)
    used=sum(r['bytes'] for r in layout.regions)
    report=dict(match=match,poses=poses,height=height,verified_pose_rows=verified_rows,
        unique_rows=len(rows),local_palettes=palettes,record_formats=dict(Counter(len(r) for r in records.values())),
        row_bytes=sum(map(len,records.values())),common_bytes=len(common),ring_bytes=len(ring),
        descriptor_bytes=len(descriptors),vm_bytes=len(vm),native_crowd_bytes=len(crowd),
        source_crowd_bytes=crowd_size,used_bytes=used,free_bytes=CAPACITY-used,
        capacity=CAPACITY,storage_verified=True,scanline_timing_verified=False,runtime_integrated=False,
        source_cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),
        regions=[r for r in layout.regions if not r['name'].startswith('row-')])
    (out/f'fight-{match:02}.bin').write_bytes(layout.image)
    (out/f'fight-{match:02}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('match','poses','row_bytes','descriptor_bytes','native_crowd_bytes','used_bytes','free_bytes')}),flush=True)
    return report


def main():
    out=ROOT/'build/128k-roster-atlas';out.mkdir(exist_ok=True)
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    reports=[];failures=[]
    for match in range(14):
        try:reports.append(build(cartridge,match,out))
        except AssertionError as error:
            failures.append(dict(match=match,error=str(error)));print(json.dumps(failures[-1]),flush=True)
    summary=dict(storage_verified=len(reports)==14,verified_matches=len(reports),failures=failures,
        verified_pose_rows=sum(r['verified_pose_rows'] for r in reports),
        runtime_integrated=False,scanline_timing_verified=False)
    (out/'validation.json').write_text(json.dumps(summary,indent=2)+'\n')
    assert not failures,failures


if __name__=='__main__':main()
