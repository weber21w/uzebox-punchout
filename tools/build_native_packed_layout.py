#!/usr/bin/env python3
"""Allocate packed row records and complete opponent ROM banks in128KiB.

PN52 row operands retain their old numeric references as virtual keys. An
RP52 checkpoint/delta index binds every key to a reordered, lossless TR47
record. Old direct-record raster consumers must reject these component images.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import read_headers
from native_pose_forest import restore as restore_poses
from native_row_predict import decode
from pack_native_packet_rows import restore as restore_packet

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY_OFFSET = 437


def holes(regions):
    result = []
    at = 0
    for region in [*sorted(regions, key=lambda r: r['address']), dict(address=131072, bytes=0)]:
        for bank in (0, 65536):
            lo, hi = max(at, bank), min(region['address'], bank+65536)
            if hi > lo:
                result.append((lo, hi))
        at = region['address']+region['bytes']
    return result


def package(keys, mapping, packet, match):
    count = len(keys)
    assert count and struct.unpack_from('<H', packet, 4)[0] == count
    pool = struct.unpack_from('<H', packet, 8)[0]
    # Reorder only the TR47 directory, not its shared literal pool. The record
    # ordinal is now the rank of the original virtual reference address.
    directory = b''.join(packet[12+mapping[str(key)]*3:15+mapping[str(key)]*3] for key in keys)
    reordered = packet[:12]+directory+packet[pool:]
    checkpoints = bytearray()
    deltas = bytearray()
    for start in range(0, count, 32):
        checkpoints += keys[start].to_bytes(3, 'little')+struct.pack('<H', len(deltas))
        for left, right in zip(keys[start:start+32], keys[start+1:start+32]):
            value = right-left
            assert 0 < value < 131072
            while value >= 128:
                deltas.append((value&127)|128)
                value >>= 7
            deltas.append(value)
    blocks = (count+31)//32
    delta_at = 20+len(checkpoints)
    packet_at = delta_at+len(deltas)
    end = packet_at+len(reordered)
    assert end < 65536
    header = struct.pack('<4sBB7H', b'RP52', match, 5, count, 20, delta_at,
                         packet_at, end, blocks, 0)
    return header+checkpoints+deltas+reordered, packet_at


def check_metadata(stream, keys):
    assert stream[:4] == b'NR45' and stream[19] == 1
    raw = stream[20:]
    assert len(raw) == struct.unpack_from('<H', stream, 8)[0]
    classes = struct.unpack_from('<H', stream, 6)[0]
    word = lambda at: struct.unpack_from('<H', raw, at)[0]
    vectors, exceptions = set(), set()
    for root in range(classes+1):
        pointer = word(root*2)
        if pointer&32768:
            vectors.add(pointer&32767)
        elif pointer:
            at = pointer+1
            for _ in range(raw[pointer]):
                other = raw[at]
                at += 1+2*(other == 255)
                flags = raw[at]
                at += 1+bool(flags&1)+bool(flags&2)+bool(flags&4)
                vectors.add(word(at))
                at += 2
                if flags&8:
                    exceptions.add(word(at))
                    at += 2
    refs = 0
    def payload(at, size, count):
        nonlocal refs
        for row in decode(raw[at:at+size], count):
            if row['spi'] is not None:
                normal, tired = row['spi'][:2]
                assert normal in keys and tired in keys, ('Unbound metadata operand', normal, tired)
                refs += 2
    for pointer in vectors-{0, 32767}:
        at = pointer+1
        mode, size = raw[pointer]>>6, raw[pointer]&63
        if size == 63:
            size = raw[at]
            at += 1
        valid = 255
        if mode == 2:
            at += 1
        elif mode == 3:
            valid = raw[at]
            at += 2
        payload(at, size, valid.bit_count())
    for pointer in exceptions-{0}:
        at = pointer+1
        for _ in range(raw[pointer]):
            _, _, mask, size = raw[at:at+4]
            at += 4
            payload(at, size, mask.bit_count())
            at += size
    return refs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--packets', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}
    def bind(path, digest=None):
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or digest == actual, path
        bindings[str(path.resolve())] = actual
        return raw
    for path in (Path(__file__), ROOT/'tools/native_pose_forest.py', ROOT/'tools/native_pose_delta.py', ROOT/'tools/native_row_predict.py',
                 ROOT/'tools/pack_native_packet_rows.py', ROOT/'tools/extract_live_fight_graphics_states.py',
                 ROOT/'assets/punchout.nes'):
        bind(path)
    for folder in (a.layouts, a.packets):
        report = json.loads(bind(folder/'validation.json'))
        assert report['passed']
        for path, digest in report['source_bindings'].items():
            bind(Path(path), digest)
    rom = read_ines(ROOT/'assets/punchout.nes')
    headers = {h.raw_match: h for h in read_headers(rom.prg)}
    cases = []
    for match in range(14):
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        original = bind(a.layouts/f'fight-{match:02}.bin', layout['sha256'])
        image = bytearray(original)
        mapping = json.loads(bind(a.packets/f'address-map-{match:02}.json'))
        packet = bind(a.packets/f'packets-{match:02}.bin')
        keys = sorted(map(int, mapping))
        wrapped, packet_at = package(keys, mapping, packet, match)
        for ordinal, key in enumerate(keys):
            assert restore_packet(wrapped[packet_at:], ordinal) == original[key:key+22]
        rows = json.loads(bind(a.layouts/f'rows-{match:02}.json'))
        key_set = set(keys)
        assert {row[k] for row in rows for k in ('normal', 'tired')} == key_set
        assert struct.unpack_from('<I', original, 32768+24)[0] in key_set
        # All old pose operands are rebound through the virtual namespace.
        count = layout['opponent_poses']
        height = layout['opponent_rows']//count
        descriptor_at = struct.unpack_from('<I', original, 32768+32)[0]
        programs = []
        for pose in range(count):
            offset, token = struct.unpack_from('<HH', original, 32768+320+pose*4)
            parent = token>>9
            programs.append(dict(parent=parent-1 if parent else None,
                program=original[descriptor_at+offset:descriptor_at+offset+(token&511)]))
        pose_refs = 0
        for commands in restore_poses(programs, height):
            for at in range(0, len(commands), 3):
                address = commands[at] | commands[at+1]<<8 | (commands[at+2]&128)<<9
                assert address in key_set
                pose_refs += 1
        stream = b''.join(original[s['address']:s['address']+s['bytes']]
            for s in layout['native_row_lookup']['segments'])
        metadata_refs = check_metadata(stream, key_set)
        old_regions = list(layout['regions'])
        removed = [r for r in old_regions if r['name'].startswith('row_pool_')]
        old_pool_bytes = sum(r['bytes'] for r in removed)
        layout['regions'] = [r for r in old_regions if r not in removed]
        map_at = struct.unpack_from('<I', original, layout['fixed_addresses']['extra']+321)[0]
        bank = headers[match].body_bank
        body = rom.prg[bank*8192:(bank+1)*8192]
        existing = {}
        for index in range(32):
            physical = struct.unpack_from('<H', original, map_at+index*2)[0]
            if physical != 65535:
                assert physical < 512
                page = body[index*256:index*256+256]
                assert original[physical*256:(physical+1)*256] == page
                assert not (physical*256 < 8173 and physical*256+256 > 7962)
                existing[page] = physical
        added = 0
        for index in range(32):
            page = body[index*256:index*256+256]
            if page not in existing:
                choices = [(hi-lo, (lo+255)&~255, hi) for lo, hi in holes(layout['regions'])
                           if ((lo+255)&~255)+256 <= hi]
                assert choices, (match, 'No whole physical ROM page fits')
                _, address, _ = min(choices)
                image[address:address+256] = page
                layout['regions'].append(dict(name=f'opponent_rom_page_{index:02}', address=address, bytes=256))
                existing[page] = address//256
                added += 1
            struct.pack_into('<H', image, map_at+index*2, existing[page])
        for index in range(32):
            physical = struct.unpack_from('<H', image, map_at+index*2)[0]
            assert image[physical*256:(physical+1)*256] == body[index*256:index*256+256]
        #21-byte overlap guarantees every <=22-byte literal span is physically
        # contiguous in at least one segment, even across a logical split.
        segments = []
        logical = 0
        for lo, hi in sorted(holes(layout['regions']), key=lambda span: (-(span[1]-span[0]), span[0])):
            size = min(hi-lo, len(wrapped)-logical)
            if size < 22:
                continue
            image[lo:lo+size] = wrapped[logical:logical+size]
            segments.append(dict(logical=logical, address=lo, bytes=size))
            layout['regions'].append(dict(name=f'packed_records_{len(segments)-1}', address=lo, bytes=size))
            logical += size
            if logical == len(wrapped):
                break
            logical -= 21
        assert logical == len(wrapped) and len(segments) <= 5, (match, logical, len(wrapped), segments)
        extra = layout['fixed_addresses']['extra']
        directory = extra+DIRECTORY_OFFSET
        assert layout['native_row_lookup']['directory']+layout['native_row_lookup']['directory_bytes'] <= directory
        assert original[directory:extra+480] == bytes(43)
        encoded = b'PS52'+struct.pack('<HBB', len(wrapped), len(segments), match)
        for part in segments:
            encoded += struct.pack('<H', part['logical'])+part['address'].to_bytes(3, 'little')+struct.pack('<H', part['bytes'])
        assert len(encoded) <= 43
        image[directory:directory+len(encoded)] = encoded
        image[32768:32772] = b'PN52'
        # Verify every record through its new persisted physical placement.
        for ordinal, key in enumerate(keys):
            restored = restore_packet(wrapped[packet_at:], ordinal)
            offset, code = struct.unpack_from('<HB', wrapped, packet_at+12+ordinal*3)
            prefix, length = 22, 0
            if code != 253:
                prefix, n = 0, 22
                while code >= n:
                    code -= n; n -= 1; prefix += 1
                length = code+1
            if length:
                at = packet_at+struct.unpack_from('<H', wrapped, packet_at+8)[0]+offset
                part = next(s for s in segments if s['logical'] <= at and at+length <= s['logical']+s['bytes'])
                physical = part['address']+at-part['logical']
                assert bytes(prefix)+image[physical:physical+length]+bytes(22-prefix-length) == restored
            assert restored == original[key:key+22]
        allowed = set(range(map_at, map_at+64)) | set(range(32768, 32772)) | set(range(directory, directory+len(encoded)))
        for region in [*removed, *[r for r in layout['regions'] if r not in old_regions]]:
            allowed.update(range(region['address'], region['address']+region['bytes']))
        assert all(x == y or i in allowed for i, (x, y) in enumerate(zip(original, image)))
        for region in layout['regions']:
            if region in old_regions:
                lo, hi = region['address'], region['address']+region['bytes']
                assert all(image[i] == original[i] or i in allowed for i in range(lo, hi))
        ordered = sorted(layout['regions'], key=lambda r: r['address'])
        assert all(x['address']+x['bytes'] <= y['address'] for x, y in zip(ordered, ordered[1:]))
        layout['used_bytes'] = sum(r['bytes'] for r in layout['regions'])
        layout['free_bytes'] = 131072-layout['used_bytes']
        layout['sha256'] = hashlib.sha256(image).hexdigest()
        layout['image_ABI'] = 'PN52'
        layout['row_segments'] = []
        layout['packed_records'] = dict(directory=directory, bytes=len(wrapped), packet_offset=packet_at,
            virtual_records=len(keys), segments=segments, virtual_key_semantics=True)
        layout['opponent_ROM_bank'] = dict(bank=bank, complete_bytes=8192, added_pages=added)
        assert layout['free_bytes'] >= 0
        (a.output/f'fight-{match:02}.bin').write_bytes(image)
        (a.output/f'fight-{match:02}.json').write_text(json.dumps(layout, indent=2)+'\n')
        (a.output/f'rows-{match:02}.json').write_text(json.dumps(rows)+'\n')
        (a.output/f'packed-{match:02}.bin').write_bytes(wrapped)
        (a.output/f'keys-{match:02}.json').write_text(json.dumps(keys)+'\n')
        for name in (f'fight-{match:02}.bin', f'fight-{match:02}.json', f'packed-{match:02}.bin', f'keys-{match:02}.json'):
            bind(a.output/name)
        case = dict(match=match, free_bytes=layout['free_bytes'], records=len(keys),
            packed_bytes=len(wrapped), old_pool_bytes=old_pool_bytes, segments=len(segments),
            complete_opponent_ROM_bytes=8192, ROM_pages_added=added,
            pose_references_bound=pose_refs, metadata_references_bound=metadata_refs,
            sha256=layout['sha256'])
        cases.append(case)
        print('PASS packed allocation', case, flush=True)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, component_only=True, runtime_integrated=False, production_selected=False,
        ship_eligible=False, image_ABI='PN52', packed_record_format='RP52/TR47', capacity=131072,
        minimum_free_bytes=min(c['free_bytes'] for c in cases), old_direct_consumers_incompatible=True,
        all_opponent_ROM_banks_complete=True, retained_metadata_and_pose_operands_unchanged=True,
        all_normal_tired_records_exact=True, cases=cases, source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
