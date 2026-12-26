#!/usr/bin/env python3
"""Build a strict live-sprite semantic index, without frame/pose selectors.

Canonical keys retain every contributing sprite and its order, tile/CHR bank,
relative X, palette, row phase and flips. Absolute X is returned separately.
Unobserved fine rows are compiled directly from CHR when their exact source
pixels are available; unavailable inputs remain explicit, never pose zero.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from audit_native_foreground_atlas import foreground_from_key
from capture_native_display import unpack, metadata
from extract_chr_graphics import read_ines
from native_foreground import normalize, render, strip
from native_port_palette import palette as port_palette
from native_row_inputs import foreground_key
from native_row_predict import BitsIn, BitsOut
from pack_native_packet_rows import restore, span
from probe_native_foreground_supplement import decode, packet as pack_records

ROOT = Path(__file__).resolve().parents[1]


def hash_key(key):
    h = 0xa7
    for v in key:
        h = (((h<<1)|(h>>7))^v)&255
    return h


def encode_vector(plans, bits):
    valid = [i for i, p in enumerate(plans) if p is not None]
    assert valid
    mask = sum(1<<i for i in valid)
    origin = min(plans[i][1] for i in valid)
    width = (max(plans[i][1] for i in valid)-origin).bit_length()
    same = len({plans[i][0] for i in valid}) == 1
    payload = BitsOut()
    if same:
        payload.put(plans[valid[0]][0], bits)
    for i in valid:
        rid, x = plans[i]
        if not same:
            payload.put(rid, bits)
        payload.put(x-origin, width)
    assert -128 <= origin <= 127 and width <= 8
    return bytes((mask, width|(16 if same else 0), origin&255))+payload.finish()


def decode_vector(raw, bits):
    mask, control, origin = raw[:3]
    assert mask and not control&224 and (control&15) <= 8
    origin = origin if origin < 128 else origin-256
    payload = BitsIn(raw[3:])
    same = bool(control&16)
    rid = payload.get(bits) if same else None
    result = []
    for fine in range(8):
        if mask&(1<<fine):
            if not same:
                rid = payload.get(bits)
            result.append((rid, origin+payload.get(control&15)))
        else:
            result.append(None)
    payload.finish()
    return result


def compile_index(match, groups, records):
    bits = (len(records)-1).bit_length()
    buckets = 1
    while buckets < min(256, max(1, (len(groups)+1)//2)):
        buckets *= 2
    result = bytearray(24+buckets*2)
    entries = []
    heads = [0]*buckets
    vectors = {}
    max_chain = 0
    for key, plans in sorted(groups.items()):
        vector = encode_vector(plans, bits)
        assert decode_vector(vector, bits) == plans
        vectors.setdefault(vector, None)
        bucket = hash_key(key)&(buckets-1)
        at = len(result)
        result += struct.pack('<HHB', heads[bucket], 0, len(key))+key
        heads[bucket] = at
        entries.append((at, vector))
    vector_at = len(result)
    for vector in vectors:
        vectors[vector] = len(result)
        result += bytes((len(vector),))+vector
    for at, vector in entries:
        struct.pack_into('<H', result, at+2, vectors[vector])
    for i, head in enumerate(heads):
        struct.pack_into('<H', result, 24+2*i, head)
        n = 0
        while head:
            n += 1
            head = struct.unpack_from('<H', result, head)[0]
        max_chain = max(max_chain, n)
    assert len(result) < 65536 and len(groups) < 65536
    result[:4] = b'FG62'
    result[4:6] = bytes((match, bits))
    struct.pack_into('<7H', result, 6, len(groups), buckets, 24, 24+2*buckets,
                     vector_at, len(result), len(records))
    result[20:24] = bytes((max(map(len, groups), default=0), max_chain, 1, 0))
    for key, plans in groups.items():
        assert lookup(result, key) == plans
    return bytes(result), dict(groups=len(groups), buckets=buckets, max_chain=max_chain,
        key_entry_bytes=vector_at-(24+buckets*2), unique_vectors=len(vectors),
        vector_bytes=len(result)-vector_at, bytes=len(result))


def lookup(raw, key):
    assert raw[:4] == b'FG62' and raw[22:24] == b'\x01\0'
    buckets = struct.unpack_from('<H', raw, 8)[0]
    head = struct.unpack_from('<H', raw, 24+2*(hash_key(key)&(buckets-1)))[0]
    while head:
        nxt, vector, n = struct.unpack_from('<HHB', raw, head)
        if n == len(key) and raw[head+5:head+5+n] == key:
            n = raw[vector]
            return decode_vector(raw[vector+1:vector+1+n], raw[5])
        head = nxt
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('captures', 'layouts', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--matches', type=int, nargs='+', default=list(range(14)))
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

    source_reports = []
    for folder in (a.captures, a.layouts):
        report = json.loads(bind(folder/'validation.json'))
        assert report['passed']
        for path, digest in report['source_bindings'].items():
            bind(Path(path), digest)
        source_reports.append(report)
    for name in ('build_native_foreground_index.py', 'native_foreground.py',
                 'native_row_inputs.py', 'native_row_predict.py', 'native_port_palette.py',
                 'audit_native_foreground_atlas.py', 'pack_native_packet_rows.py',
                 'probe_native_foreground_supplement.py'):
        bind(ROOT/'tools'/name)
    bind(ROOT/'assets/punchout.nes')
    chr_rom = read_ines(ROOT/'assets/punchout.nes').chr_rom
    cases = []
    for match in a.matches:
        image = bind(a.layouts/f'fight-{match:02}.bin')
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(image).hexdigest() == layout['sha256']
        packed = layout['packed_records']
        packet = bytearray(packed['bytes'])
        for part in packed['segments']:
            packet[part['logical']:part['logical']+part['bytes']] = image[part['address']:part['address']+part['bytes']]
        records = [restore(packet, i) for i in range(packed['records'])]
        original_count = len(records)
        record_ids = {row:i for i, row in enumerate(records)}
        tables, blue = image[31744:32512], image[32816]
        triplets = {}
        for code in range(256):
            triplets.setdefault(bytes(tables[ch*256+code] for ch in range(3)), code)
        colors = port_palette(match)
        by_strip = {}
        for rid, record in enumerate(records):
            left, pixels = strip(decode(record, tables, blue), blue)
            by_strip.setdefault(pixels, []).append((rid, left, len(span(record)[1])))
        zero = records.index(bytes(22))
        queries = {}
        observations = []
        weighted = 0
        key_cache = {}
        independent = 0
        for case in (c for c in source_reports[0]['cases'] if c['match'] == match):
            path = a.captures/case['snapshot_file']
            bind(path, case['sha256'])
            weights = Counter(case['fields'])
            for index, snapshot in enumerate(unpack(path)):
                m = metadata(snapshot)
                oam = snapshot[2048:2304]
                height = 16 if m['control']&32 else 8
                for y in range(80, 224):
                    raw = foreground_key(oam, height, m['low_fe'], m['high_fe'], y)
                    if raw not in key_cache:
                        key_cache[raw] = normalize(raw)
                    anchor, shift, key = key_cache[raw]
                    if not key:
                        continue
                    fine = (y+shift)&7
                    identity = (key, fine)
                    if identity not in queries:
                        pixels = render(chr_rom, key, fine, colors, blue)
                        first, cropped = strip(pixels, blue)
                        queries[identity] = dict(first=first, pixels=cropped, lo=anchor, hi=anchor)
                    info = queries[identity]
                    info['lo'] = min(info['lo'], anchor)
                    info['hi'] = max(info['hi'], anchor)
                    # Check normalization and placement against the separate
                    # absolute-X foreground key renderer, never a pose ID.
                    want = foreground_from_key(chr_rom, raw, y&7, colors, blue)
                    got = bytearray((blue,))*224
                    for x, value in enumerate(info['pixels'], anchor+info['first']-16):
                        assert 0 <= x < 224
                        got[x] = value
                    assert got == want, (match, case['profile'], index, y)
                    independent += 1
                    weighted += weights[index]
                    observations.append((key, fine, anchor))
        groups = {}
        unavailable = []
        bad_geometry = []
        for key in sorted({k for k, fine in queries}):
            plans = []
            for fine in range(8):
                pixels = render(chr_rom, key, fine, colors, blue)
                first, cropped = strip(pixels, blue)
                if not cropped:
                    plans.append((zero, 0))
                    continue
                info = queries.get((key, fine))
                options = []
                for rid, pad, cost in by_strip.get(cropped, []):
                    origin = first-pad
                    if not -128 <= origin <= 127:
                        continue
                    if info and not (16 <= info['lo']+8+origin and info['hi']+8+origin <= 143):
                        continue
                    options.append(((cost, abs(2*pad+len(cropped)-64), rid), rid, origin))
                if not options and len(cropped) <= 64:
                    # A stored strip can have the right pixels but the wrong
                    # padding for this live translation. Encode another exact
                    # alignment, keeping every old ID stable and every color.
                    for pad in range(65-len(cropped)):
                        origin = first-pad
                        if not -128 <= origin <= 127 or (info and not
                            (16 <= info['lo']+8+origin and info['hi']+8+origin <= 143)):
                            continue
                        full = bytes((blue,))*pad+cropped+bytes((blue,))*(64-pad-len(cropped))
                        triples = [full[i:i+3] for i in range(0, 63, 3)]
                        if any(t not in triplets for t in triples):
                            continue
                        raw = bytes(triplets[t] for t in triples)+bytes((full[-1]^blue,))
                        assert decode(raw, tables, blue) == full
                        rid = record_ids.get(raw)
                        cost = len(span(raw)[1])
                        options.append(((cost, abs(2*pad+len(cropped)-64),
                                         rid if rid is not None else len(records), pad), rid, origin, raw, pad))
                    if options:
                        _, rid, origin, raw, pad = min(options)
                        if rid is None:
                            rid = len(records)
                            record_ids[raw] = rid
                            records.append(raw)
                            by_strip.setdefault(cropped, []).append((rid, pad, len(span(raw)[1])))
                        options = [((len(span(raw)[1]), abs(2*pad+len(cropped)-64), rid), rid, origin)]
                if options:
                    _, rid, origin = min(options)
                    plans.append((rid, origin))
                else:
                    plans.append(None)
                    missing = dict(key=key.hex(), fine=fine, first=first, anchors=info,
                                   pixels=cropped.hex(), observed=info is not None)
                    if missing['anchors'] is not None:
                        missing['anchors'] = {k:v for k,v in info.items() if k != 'pixels'}
                    (bad_geometry if cropped in by_strip else unavailable).append(missing)
            assert any(p is not None for p in plans)
            groups[key] = plans
        assert not any(v['observed'] for v in unavailable), (match, 'Missing observed source', unavailable[:1])
        assert not any(v['observed'] for v in bad_geometry), (match, 'Invalid captured source position', bad_geometry[:1])
        blob, costs = compile_index(match, groups, records)
        new_packet = bytes(packet) if len(records) == original_count else pack_records(records)
        assert all(restore(new_packet, i) == restore(packet, i) for i in range(original_count))
        for key, fine, anchor in observations:
            plan = lookup(blob, key)[fine]
            assert plan is not None
            rid, origin = plan
            selected = decode(records[rid], tables, blue)
            got = bytearray((blue,))*256
            if rid != zero:
                assert 16 <= anchor+8+origin <= 143
                at = origin
                for i, v in enumerate(selected):
                    if 0 <= at+i < 256:
                        got[at+i] = v
            assert got == render(chr_rom, key, fine, colors, blue)
        for name, data in ((f'index-{match:02}.bin', blob),
            (f'packets-{match:02}.bin', new_packet),
            (f'groups-{match:02}.json', (json.dumps([dict(key=k.hex(), plans=v) for k, v in groups.items()])+'\n').encode()),
            (f'unknown-{match:02}.json', (json.dumps(dict(unavailable=unavailable, bad_geometry=bad_geometry))+'\n').encode())):
            (out/name).write_bytes(data)
            bind(out/name)
        descriptor = next(r['bytes'] for r in layout['regions'] if r['name'] == 'opponent_pose_descriptors')
        item = dict(match=match, normalized_keys=len(groups), independent_observations=independent,
            weighted_observations=weighted, index=costs, old_pose_descriptor_bytes=descriptor,
            free_bytes=layout['free_bytes'], available_if_pose_descriptors_replaced=descriptor+layout['free_bytes'],
            index_size_fits_total_free=costs['bytes'] <= descriptor+layout['free_bytes'],
            unobserved_unavailable_fine_rows=len(unavailable), unobserved_geometry_failures=len(bad_geometry))
        item.update(added_alignment_or_CHR_fine_records=len(records)-original_count,
                    new_packet_bytes=len(new_packet), packet_growth=len(new_packet)-len(packet))
        cases.append(item)
        print(json.dumps(item), flush=True)
        (out/'progress.json').write_text(json.dumps(cases, indent=2)+'\n')
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        format='FG62', exact_live_sprite_keys=True, snapshot_or_frame_selectors=False,
        independent_source_and_position_checks=True, physically_allocated=False,
        cases=cases, source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
