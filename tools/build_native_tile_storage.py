#!/usr/bin/env python3
"""Build an 8 KiB native SPI prefix with ROM streams and persistent tiles.

Runs every original-ROM entrance to establish the shadow's initial contents.
Existing native sparse pages retain their physical addresses. This prefix is
not a whole-fight image, a runtime frontend, or a distributed cartridge.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from capture_native_mac_contexts import live_entry

ROOT=Path(__file__).resolve().parents[1]


def shadow_addresses():
    return ([0x2163+y*32+x for y in range(19) for x in range(5)]+
        [0x2228+y*32+x for y in range(6) for x in range(17)]+
        [0x2361,0x2362,0x2368]+list(range(0x23E3,0x23E6))+list(range(0x2718,0x2720)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native-data',type=Path,required=True)
    p.add_argument('--streams',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    old=json.loads(read(a.native_data/'manifest.json'))
    oracle=json.loads(read(a.streams/'validation.json'));assert oracle['passed']
    streams=read(a.streams/'streams.bin');assert len(streams)==2330
    assert hashlib.sha256(streams).hexdigest()==oracle['stream_pool_sha256']
    assert (oracle['stream_first'],oracle['stream_last'])==(0x8A9B,0x93B4)
    for path in (Path(__file__),ROOT/'tools/capture_native_mac_contexts.py',ROOT/'assets/punchout.nes',ROOT/'src/PunchOutNativeTileStorage.h'):read(path)
    positions=shadow_addresses();assert len(positions)==len(set(positions))==211
    expected_shadow=None;cases=[]
    for match in range(14):
        native=read(a.native_data/f'm{match:02}.bin')
        assert len(native)<=5632 and len(native)%256==0
        assert hashlib.sha256(native).hexdigest()==old['matches'][match]['sha256']
        memory,cpu=live_entry(match)
        initial=bytes(memory.ppu[address] for address in positions)
        if expected_shadow is None:expected_shadow=initial
        assert initial==expected_shadow,('Opponent needs different entrance shadow',match)
        assert memory[0x69]==1
        prefix=bytearray(8192);prefix[:len(native)]=native
        map_changes=[]
        for index in range(10):
            virtual=0xC8+index;at=(virtual-0x80)*2
            assert struct.unpack_from('<H',native,at)[0]==65535
            struct.pack_into('<H',prefix,at,22+index);map_changes.extend((at,at+1))
        prefix[5632:5632+len(streams)]=streams
        prefix[7962:7962+211]=initial
        for at in range(len(native)):
            if at not in map_changes:assert prefix[at]==native[at]
        for offset,value in enumerate(streams):
            virtual=0xC800+offset;page=struct.unpack_from('<H',prefix,((virtual>>8)-0x80)*2)[0]
            assert prefix[page*256+(virtual&255)]==value
        (out/f'prefix-{match:02}.bin').write_bytes(prefix)
        (out/f'initial-{match:02}.ppu').write_bytes(memory.ppu[0x2000:0x2800])
        cases.append(dict(match=match,native_bytes=len(native),prefix_bytes=len(prefix),
            allocated_bytes=len(native)+2560,unallocated_native_gap=5632-len(native),
            shadow_bytes=len(initial),original_handoff_ram_verified=True,
            entrance_field=memory.frame,chr_bank=memory[0x69],
            sha256=hashlib.sha256(prefix).hexdigest(),initial_ppu_sha256=hashlib.sha256(memory.ppu[0x2000:0x2800]).hexdigest()))
        print('Verified original entrance and prefix',match,flush=True)
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    (out/'shadow-addresses.json').write_text(json.dumps(positions)+'\n')
    report=dict(passed=True,runtime_integrated=False,whole_image_allocated=False,ship_eligible=False,
        native_map_at=0,tile_program_at=5632,tile_virtual=0xC800,original_tile_source=0x8A9B,
        program_bytes=2330,shadow_at=7962,shadow_bytes=211,shadow_padding_cells=7,
        shadow_identical_all_14=True,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS 14 native prefixes; ten pages share tile streams and shadow')


if __name__=='__main__':main()
