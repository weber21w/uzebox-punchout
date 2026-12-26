#!/usr/bin/env python3
"""Retain exact additional foreground rows inside each 128 KiB SC57 image.

TR47 IDs already used by pose/NR52 programs remain stable. Only packet and
metadata placement, descriptor directories, and unused RGB columns may change.
The live semantic resolver is still required; this is not a release builder.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_native_packed_layout import holes
from pack_native_packet_rows import restore
from probe_native_foreground_supplement import decode

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--supplement', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or actual == expected, path
        bindings[str(path.resolve())] = actual
        return raw

    reports = []
    for folder in (a.layouts, a.supplement):
        report = json.loads(bind(folder/'validation.json'))
        assert report['passed']
        for path, digest in report['source_bindings'].items():
            bind(Path(path), digest)
        reports.append(report)
    assert reports[0]['source_cache'] == 'SC57'
    assert reports[1]['all_missing_strips_encodable'] and reports[1]['all_old_record_RGB_unchanged']
    for path in (Path(__file__), ROOT/'tools/build_native_packed_layout.py',
                 ROOT/'tools/pack_native_packet_rows.py', ROOT/'tools/probe_native_foreground_supplement.py'):
        bind(path)
    cases = []
    for old_case, extra_case in zip(reports[0]['cases'], reports[1]['cases']):
        match = old_case['match']
        assert extra_case['match'] == match
        original = bind(a.layouts/f'fight-{match:02}.bin', old_case['sha256'])
        image = bytearray(original)
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        old_regions = list(layout['regions'])
        old_packet = bytearray(layout['packed_records']['bytes'])
        for part in layout['packed_records']['segments']:
            old_packet[part['logical']:part['logical']+part['bytes']] = original[part['address']:part['address']+part['bytes']]
        packet = bind(a.supplement/f'packets-{match:02}.bin')
        tables = bind(a.supplement/f'rgb-{match:02}.bin')
        rows = json.loads(bind(a.supplement/f'rows-{match:02}.json'))
        old_count = layout['packed_records']['records']
        count = struct.unpack_from('<H', packet, 4)[0]
        assert count == old_count+extra_case['added_records']
        blue = image[32816]
        assert tables[:256] == original[31744:32000]
        for i in range(old_count):
            raw = restore(packet, i)
            assert raw == restore(old_packet, i)
            assert decode(raw, tables, blue) == decode(raw, original[31744:32512], blue)
        for row in rows:
            assert row['encodable']
            pixels = decode(restore(packet, row['record_id']), tables, blue)
            left = row['padding_left']
            strip = bytes.fromhex(row['pixels'])
            assert pixels == bytes((blue,))*left+strip+bytes((blue,))*(64-left-len(strip))
        lookup = b''.join(original[s['address']:s['address']+s['bytes']]
                          for s in layout['native_row_lookup']['segments'])
        assert hashlib.sha256(lookup).hexdigest() == layout['native_row_lookup']['stream_sha256']
        removed = []
        if packet != old_packet:
            removed = [r for r in old_regions if r['name'].startswith(('direct_records_', 'native_row_lookup_'))]
            layout['regions'] = [r for r in old_regions if r not in removed]

            def put(name, raw, at):
                assert at//65536 == (at+len(raw)-1)//65536
                assert all(at+len(raw) <= r['address'] or at >= r['address']+r['bytes'] for r in layout['regions'])
                image[at:at+len(raw)] = raw
                layout['regions'].append(dict(name=name, address=at, bytes=len(raw)))

            old_base = layout['packed_records']['segments'][0]['address']
            choices = [(int(not lo <= old_base <= hi-len(packet)), hi-lo,
                        old_base if lo <= old_base <= hi-len(packet) else lo)
                       for lo, hi in holes(layout['regions']) if hi-lo >= len(packet)]
            moved_cache = []
            if not choices:
                # Hippo's cold cache immediately follows the old packet.
                # Relocate its still-empty mutable storage, using SC57's
                # existing physical-address fields rather than splitting TR47.
                moved_cache = [r for r in layout['regions'] if r['name'] in
                               ('native_expanded_sources', 'native_source_tags')]
                assert len(moved_cache) == 2
                removed.extend(moved_cache)
                layout['regions'] = [r for r in layout['regions'] if r not in moved_cache]
                choices = [(int(not lo <= old_base <= hi-len(packet)), hi-lo,
                            old_base if lo <= old_base <= hi-len(packet) else lo)
                           for lo, hi in holes(layout['regions']) if hi-lo >= len(packet)]
            assert choices, (match, 'No bank-contained packet placement')
            _, _, at = min(choices)
            put('direct_records_0', packet, at)
            parts = [dict(logical=0, address=at, bytes=len(packet))]
            metadata_parts = []
            logical = 0
            for lo, hi in sorted(holes(layout['regions']), key=lambda h: (-(h[1]-h[0]), h[0])):
                n = min(hi-lo, len(lookup)-logical)
                if not n:
                    continue
                put(f'native_row_lookup_{len(metadata_parts)}', lookup[logical:logical+n], lo)
                metadata_parts.append(dict(logical=logical, address=lo, bytes=n))
                logical += n
                if logical == len(lookup):
                    break
            assert logical == len(lookup) and len(metadata_parts) <= 6
            extra = layout['fixed_addresses']['extra']
            directory = b'NR52'+struct.pack('<HBH', 704, len(metadata_parts), len(lookup))
            for part in metadata_parts:
                directory += part['address'].to_bytes(3, 'little')+struct.pack('<H', part['bytes'])
            image[extra+398:extra+437] = directory.ljust(39, b'\0')
            directory = b'PT52'+struct.pack('<HBB', len(packet), 1, match)
            directory += struct.pack('<H', 0)+at.to_bytes(3, 'little')+struct.pack('<H', len(packet))
            image[extra+437:extra+480] = directory.ljust(43, b'\0')
            struct.pack_into('<H', image, extra+26, count)
            for region in moved_cache:
                old_at, n = region['address'], region['bytes']
                choices = [(hi-lo, lo) for lo, hi in holes(layout['regions']) if hi-lo >= n]
                assert choices, (match, region['name'], 'No cache placement')
                _, new_at = min(choices)
                put(region['name'], original[old_at:old_at+n], new_at)
                pixel = region['name'] == 'native_expanded_sources'
                layout['native_source_cache']['pixels' if pixel else 'tags'] = new_at
                image[extra+(8 if pixel else 11):extra+(11 if pixel else 14)] = new_at.to_bytes(3, 'little')
            layout['packed_records'].update(bytes=len(packet), records=count, segments=parts)
            layout['native_row_lookup'].update(segments=metadata_parts,
                                              directory_bytes=9+5*len(metadata_parts))
        image[31744:32512] = tables
        # Permitted changes are new packet/metadata allocations, their old
        # regions, explicit directories/count, and the body's two RGB pages.
        allowed = set(range(32000, 32512))
        extra = layout['fixed_addresses']['extra']
        allowed.update(range(extra+26, extra+28))
        allowed.update(range(extra+8, extra+14))
        allowed.update(range(extra+398, extra+480))
        for region in [*removed, *[r for r in layout['regions'] if r not in old_regions]]:
            allowed.update(range(region['address'], region['address']+region['bytes']))
        assert all(x == y or i in allowed for i, (x, y) in enumerate(zip(original, image)))
        for region in old_regions:
            if region not in removed and region['name'] not in ('extra', 'body_rgb_tables'):
                at, n = region['address'], region['bytes']
                assert image[at:at+n] == original[at:at+n], (match, region['name'])
        ordered = sorted(layout['regions'], key=lambda r:r['address'])
        assert len(image) == 131072 and all(r['address']+r['bytes'] <= 131072 for r in ordered)
        assert all(x['address']+x['bytes'] <= y['address'] for x, y in zip(ordered, ordered[1:]))
        assert b''.join(image[s['address']:s['address']+s['bytes']]
                        for s in layout['native_row_lookup']['segments']) == lookup
        layout['used_bytes'] = sum(r['bytes'] for r in ordered)
        layout['free_bytes'] = 131072-layout['used_bytes']
        assert layout['free_bytes'] == old_case['free_bytes']-(len(packet)-len(old_packet))
        layout['sha256'] = hashlib.sha256(image).hexdigest()
        layout['foreground_supplement'] = dict(rows=len(rows), source_audit='native-foreground-atlas-v61',
            semantic_resolver_integrated=False, old_record_IDs_unchanged=True,
            table_edits=extra_case['table_edits'])
        for name, raw in ((f'fight-{match:02}.bin', image),
                          (f'fight-{match:02}.json', (json.dumps(layout, indent=2)+'\n').encode())):
            (out/name).write_bytes(raw)
            bind(out/name)
        item = dict(match=match, sha256=layout['sha256'], added_records=count-old_count,
            packet_bytes=len(packet), packet_segments=len(layout['packed_records']['segments']),
            metadata_segments=len(layout['native_row_lookup']['segments']), free_bytes=layout['free_bytes'])
        cases.append(item)
        print('PASS allocated foreground supplement', item, flush=True)
    assert len(cases) == 14
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        production_selected=False, image_ABI='PN52', source_cache='SC57', metadata_format='NR52',
        packet_directory='PT52', command_stride=10, source_slots=144, capacity=131072,
        old_record_IDs_and_RGB_unchanged=True, retained_ROM_graphics_and_audio=True,
        glyph_metadata_operands_unchanged=True, first_RGB_page_unchanged=True,
        all_audited_foreground_strips_allocated=True, semantic_resolver_integrated=False,
        added_records=sum(c['added_records'] for c in cases),
        minimum_free_bytes=min(c['free_bytes'] for c in cases), cases=cases, source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
