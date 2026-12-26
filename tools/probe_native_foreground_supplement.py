#!/usr/bin/env python3
"""Measure exact missing foreground rows against the resident triplet codec.

This never edits an allocated image. It keeps all existing TR47 IDs stable,
tries every legal blue-padding origin, and measures a hypothetical appended
packet only when the current RGB lookup tables encode every required pixel.
Unrepresentable rows remain explicit failures, never nearest-color matches.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from pack_native_packet_rows import pack_spans, restore, span

ROOT = Path(__file__).resolve().parents[1]


def decode(record, tables, blue):
    return bytes(tables[channel*256+code] for code in record[:21]
                 for channel in range(3))+bytes((record[21]^blue,))


def encode_strip(strip, tables, blue):
    if len(strip) > 64:
        return None
    lookup = {}
    for code in range(256):
        triple = bytes(tables[channel*256+code] for channel in range(3))
        lookup.setdefault(triple, code)
    options = []
    for left in range(65-len(strip)):
        pixels = bytes((blue,))*left+strip+bytes((blue,))*(64-len(strip)-left)
        triples = [pixels[i:i+3] for i in range(0, 63, 3)]
        if any(triple not in lookup for triple in triples):
            continue
        record = bytes(lookup[triple] for triple in triples)+bytes((pixels[-1]^blue,))
        assert decode(record, tables, blue) == pixels
        prefix, literal = span(record)
        options.append(((len(literal), abs(2*left+len(strip)-64), record), left, record))
    if not options:
        return None
    _, left, record = min(options)
    return left, record


def packet(records):
    trimmed = [span(row) for row in records]
    pool, offsets = pack_spans(v for _, v in trimmed)
    directory = bytearray()
    for prefix, literal in trimmed:
        code = 253 if not literal else prefix*(45-prefix)//2+len(literal)-1
        directory += struct.pack('<HB', offsets[literal], code)
    size = 12+len(directory)+len(pool)
    assert size < 65536 and len(records) < 65536
    result = struct.pack('<4s4H', b'TR47', len(records), 12, 12+len(directory), size)+directory+pool
    assert all(restore(result, i) == raw for i, raw in enumerate(records))
    return result


def extend_columns(strip, tables, blue, records, mutable):
    """Use only unused codes, retaining every first-column/crowd/font byte."""
    used = {code for row in records for code in row[:21]}
    free = set(range(64, 256))-used-set(range(mutable, mutable+36))
    known = {bytes(tables[ch*256+c] for ch in range(3)) for c in range(256)}
    options = []
    for left in range(65-len(strip)):
        pixels = bytes((blue,))*left+strip+bytes((blue,))*(64-len(strip)-left)
        needed = sorted({pixels[i:i+3] for i in range(0, 63, 3)}-known)
        remaining = set(free)
        edits = []
        for triple in needed:
            slots = [code for code in remaining if tables[code] == triple[0]]
            if not slots:
                break
            code = min(slots)
            remaining.remove(code)
            edits.append((code, triple))
        else:
            options.append(((len(edits), abs(2*left+len(strip)-64), left), edits))
    if not options:
        return None
    _, edits = min(options)
    changed = bytearray(tables)
    for code, triple in edits:
        assert code not in used and changed[code] == triple[0]
        changed[256+code], changed[512+code] = triple[1:]
    assert changed[:256] == tables[:256]
    assert all(decode(row, changed, blue) == decode(row, tables, blue) for row in records)
    return bytes(changed), [dict(code=c, colors=list(t)) for c, t in edits]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--audit', type=Path, required=True)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--extend-unused-columns', action='store_true',
        help='Permit unused body codes to gain exact second/third colors; retain the full first page')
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

    audit = json.loads(bind(a.audit/'validation.json'))
    assert audit['passed'] and audit['audit_only'] and audit['preserved_existing_port_palette']
    for path, digest in audit['source_bindings'].items():
        bind(Path(path), digest)
    for path in (Path(__file__), ROOT/'tools/pack_native_packet_rows.py'):
        bind(path)
    cases = []
    for match in sorted({c['match'] for c in audit['cases']}):
        image = bind(a.layouts/f'fight-{match:02}.bin')
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(image).hexdigest() == layout['sha256']
        packed = layout['packed_records']
        original = bytearray(packed['bytes'])
        for part in packed['segments']:
            start, n = part['address'], part['bytes']
            original[part['logical']:part['logical']+n] = image[start:start+n]
        records = [restore(original, i) for i in range(packed['records'])]
        original_count = len(records)
        ids = {raw: i for i, raw in enumerate(records)}
        tables, blue = image[31744:32512], image[32816]
        original_tables = tables
        missing = json.loads(bind(a.audit/f'm{match:02}-missing-strips.json'))
        counts = Counter()
        plans = []
        table_edits = []
        for item in missing:
            strip = bytes.fromhex(item['pixels'])
            assert len(strip) == item['width']
            selected = encode_strip(strip, tables, blue)
            if selected is None and a.extend_unused_columns and len(strip) <= 64:
                extended = extend_columns(strip, tables, blue, records, image[31552])
                if extended is not None:
                    tables, edits = extended
                    table_edits.extend(edits)
                    selected = encode_strip(strip, tables, blue)
                    assert selected is not None
            if selected is None:
                counts['unencodable_strips'] += 1
                plans.append(dict(item, encodable=False))
                continue
            left, record = selected
            if record not in ids:
                ids[record] = len(records)
                records.append(record)
            counts['encodable_strips'] += 1
            restored = decode(records[ids[record]], tables, blue)
            assert restored == bytes((blue,))*left+strip+bytes((blue,))*(64-left-len(strip))
            plans.append(dict(item, encodable=True, record_id=ids[record], padding_left=left))
        candidate = packet(records)
        # Every old record keeps its ID and bytes, even when the literal pool
        # is repacked. The candidate is evidence only, not a physical layout.
        assert all(restore(candidate, i) == restore(original, i) for i in range(original_count))
        assert all(decode(row, tables, blue) == decode(row, original_tables, blue)
                   for row in records[:original_count])
        for plan in plans:
            if plan['encodable']:
                px = decode(records[plan['record_id']], tables, blue)
                left = plan['padding_left']
                assert px[left:left+plan['width']] == bytes.fromhex(plan['pixels'])
        path = out/f'packets-{match:02}.bin'
        path.write_bytes(candidate)
        bind(path)
        path = out/f'rgb-{match:02}.bin'
        path.write_bytes(tables)
        bind(path)
        path = out/f'rows-{match:02}.json'
        path.write_text(json.dumps(plans, indent=2)+'\n')
        bind(path)
        item = dict(match=match, missing_strips=len(missing), counters=dict(counts),
            old_records=original_count, added_records=len(records)-original_count,
            old_packet_bytes=len(original), partial_candidate_bytes=len(candidate),
            partial_candidate_delta=len(candidate)-len(original),
            all_missing_strips_encodable=not counts['unencodable_strips'],
            old_IDs_and_records_byte_exact=True, allocated=False)
        item.update(table_edits=table_edits, all_old_record_RGB_unchanged=True,
                    first_RGB_page_unchanged=tables[:256] == original_tables[:256])
        cases.append(item)
        print(json.dumps(item), flush=True)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        old_IDs_and_records_byte_exact=True, existing_RGB_tables_unchanged=not any(c['table_edits'] for c in cases),
        all_old_record_RGB_unchanged=True, first_RGB_page_unchanged=True,
        measured_all_padding_origins=True, all_missing_strips_encodable=all(
            c['all_missing_strips_encodable'] for c in cases), allocated=False,
        cases=cases, source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
