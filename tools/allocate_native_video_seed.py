#!/usr/bin/env python3
"""Add exact entrance graphics/OAM seeds to the reserved PN45 extension.

All old pixel/audio/table addresses and owned bytes remain unchanged, except
the previously zero extension at EXTRA+480. This is a component allocation;
the production handoff reader and native frontend have not selected it.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from capture_bout_intros import capture

ROOT = Path(__file__).resolve().parents[1]
REGISTERS = [0x10, 0x13, 0x14, 0x15, 0x16, 0x17, 0x20, 0x21,
             0x63, 0x64, 0x66, 0x67, 0x69, 0x80, 0x81, 0x82,
             0xb0, 0xb1, 0xb2, 0xb3, *range(0xa0, 0xac)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--audit', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path, digest=None):
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or actual == digest, path
        bindings[str(path.resolve())] = actual
        return raw

    audit = json.loads(bind(a.audit/'validation.json'))
    assert audit['passed'] and audit['original_ROM_executed']
    assert audit['full_entrance_PPU_and_visible_OAM']
    assert {case['match'] for case in audit['cases']} == set(range(14))
    for path, digest in audit['source_bindings'].items():
        bind(Path(path), digest)
    layouts = json.loads(bind(a.layouts/'validation.json'))
    assert layouts['passed'] and layouts['image_ABI'] == 'PN45'
    bind(ROOT/'tools/capture_bout_intros.py')
    bind(Path(__file__))
    assert len(REGISTERS) == len(set(REGISTERS)) == 32
    cases = []
    for match in range(14):
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        original = bind(a.layouts/f'fight-{match:02}.bin', layout['sha256'])
        image = bytearray(original)
        assert len(image) == 131072
        entry = capture(match)['handoff_ram']
        # The supplied original-NMI audit reconstructed the full entrance and
        # compared its handoff RAM with this exact cache via live_entry().
        bind(ROOT/f'default/playable/entrances/{match:02}.bin')
        seed = b'VH50'+bytes(entry[address] for address in REGISTERS)+entry[512:768]
        assert len(seed) == 292
        regions = sorted(layout['regions'], key=lambda item: item['address'])
        assert all(x['address']+x['bytes'] <= y['address'] for x, y in zip(regions, regions[1:]))
        holes = []
        at = 0
        for region in [*regions, dict(address=131072, bytes=0)]:
            lo, hi = at, region['address']
            for bank in (0, 65536):
                left, right = max(lo, bank), min(hi, bank+65536)
                if right > left:
                    holes.append((left, right))
            at = region['address']+region['bytes']
        segments = []
        offset = 0
        map_at = struct.unpack_from('<I', image, layout['fixed_addresses']['extra']+321)[0]
        mapped_pages = {page for page in struct.unpack_from('<128H', image, map_at) if page < 512}
        for lo, hi in sorted(holes, key=lambda span: (-(span[1]-span[0]), span[0])):
            count = min(hi-lo, len(seed)-offset)
            if not count:
                break
            assert not any(lo < page*256+256 and page*256 < lo+count for page in mapped_pages), (
                match, 'Unowned hole aliases a mapped ROM page', lo, count)
            image[lo:lo+count] = seed[offset:offset+count]
            segments.append(dict(logical=offset, address=lo, bytes=count))
            layout['regions'].append(dict(name=f'native_video_seed_{len(segments)-1}',
                address=lo, bytes=count))
            offset += count
        assert offset == len(seed) and len(segments) <= 4
        directory = layout['fixed_addresses']['extra']+480
        old_lookup_end = layout['native_row_lookup']['directory']+layout['native_row_lookup']['directory_bytes']
        assert old_lookup_end <= directory and original[directory:directory+32] == bytes(32)
        raw = b'NV51'+struct.pack('<HBB', len(seed), len(segments), match)
        for segment in segments:
            raw += segment['address'].to_bytes(3, 'little')+struct.pack('<H', segment['bytes'])
        assert len(raw) <= 32
        image[directory:directory+len(raw)] = raw
        # Reconstruct from the persisted directory rather than the allocator's
        # segment list, checking transfer-bank bounds and the seed byte order.
        size, count, stored_match = struct.unpack_from('<HBB', image, directory+4)
        assert stored_match == match
        restored = bytearray()
        for i in range(count):
            at = directory+8+i*5
            physical = int.from_bytes(image[at:at+3], 'little')
            length = struct.unpack_from('<H', image, at+3)[0]
            assert length and physical+length <= 131072
            assert physical//65536 == (physical+length-1)//65536
            restored += image[physical:physical+length]
        assert len(restored) == size and restored == seed
        assert bytes(restored[36:]) == entry[512:768]
        assert {address: restored[4+i] for i, address in enumerate(REGISTERS)} == {
            address: entry[address] for address in REGISTERS}
        allowed = set(range(directory, directory+len(raw)))
        for segment in segments:
            allowed.update(range(segment['address'], segment['address']+segment['bytes']))
        assert all(old == new or i in allowed for i, (old, new) in enumerate(zip(original, image)))
        for region in regions:
            lo, hi = region['address'], region['address']+region['bytes']
            assert all(image[i] == original[i] or directory <= i < directory+len(raw) for i in range(lo, hi))
        layout['used_bytes'] += len(seed)
        layout['free_bytes'] -= len(seed)
        assert layout['free_bytes'] >= 0
        layout['sha256'] = hashlib.sha256(image).hexdigest()
        layout['native_video_seed'] = dict(format='VH50', directory=directory,
            directory_bytes=len(raw), registers=REGISTERS, bytes=len(seed), segments=segments,
            original_handoff_RAM_sha256=hashlib.sha256(entry).hexdigest())
        (a.output/f'fight-{match:02}.bin').write_bytes(image)
        (a.output/f'fight-{match:02}.json').write_text(json.dumps(layout, indent=2)+'\n')
        (a.output/f'rows-{match:02}.json').write_bytes(bind(a.layouts/f'rows-{match:02}.json'))
        bind(a.output/f'fight-{match:02}.bin')
        bind(a.output/f'fight-{match:02}.json')
        cases.append(dict(match=match, seed_bytes=len(seed), seed_segments=len(segments),
            free_bytes=layout['free_bytes'], sha256=layout['sha256']))
        print('PASS seed allocation', cases[-1], flush=True)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, component_only=True, production_selected=False,
        runtime_integrated=False, ship_eligible=False, image_ABI='PN45', extension='NV51',
        original_owned_bytes_preserved_except_reserved_extension=True,
        pixel_audio_and_table_addresses_unchanged=True, seed_format='VH50',
        seed_bytes_per_profile=292, graphics_registers=REGISTERS,
        previous_layout_provenance_is_historical=True,
        minimum_free_bytes=min(case['free_bytes'] for case in cases), cases=cases,
        source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
