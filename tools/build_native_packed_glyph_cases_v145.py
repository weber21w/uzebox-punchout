#!/usr/bin/env python3
"""Pack every existing case offset/anchor, preserving exact glyph and role data."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = (('legacy', 'Legacy', 1530, 14, 8), ('Mac', 'Mac', 1576, 14, 5),
            ('edge', 'Edge', 219, 11, 3), ('referee', 'Referee', 346, 14, 6))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args()
    old = ROOT / f'build/native-tagged-glyphs-{args.compiler}-v144'
    out = ROOT / f'build/native-packed-glyph-cases-{args.compiler}-v145'
    out.mkdir(exist_ok=True)
    output = out / 'validation.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve(); raw = path.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
        assert expected is None or sha == expected, path
        assert bindings.get(str(path), sha) == sha, path
        bindings[str(path)] = sha
        return raw

    prior = json.loads(bind(ROOT / 'build/native-tagged-glyphs-verification-v144.json'))
    assert prior['passed']
    proof = json.loads(bind(old / 'validation.json')); assert proof['passed']
    for path, sha in proof['source_bindings'].items(): bind(path, sha)
    manifest = json.loads(bind(old / 'catalog.json'))
    original = bind(old / 'case-map.bin')
    packed = bytearray(); families = []; first = 0
    for kind, label, count, offset_bits, anchor_bits in FAMILIES:
        width = offset_bits + anchor_bits
        data = bytearray((count * width + 7) // 8)
        for index in range(count):
            i = first + index; case = manifest['cases'][i]
            assert case['kind'] == kind
            offset = manifest['record_offsets'][case['record_id']]
            anchor = case['anchor']
            assert offset < 1 << offset_bits and anchor < 1 << anchor_bits
            assert original[i * 3:i * 3 + 3] == offset.to_bytes(2, 'little') + bytes((anchor,))
            word = offset | anchor << offset_bits
            bit = index * width
            for shift in range(width):
                if word >> shift & 1: data[(bit + shift) // 8] |= 1 << ((bit + shift) % 8)
        families.append(dict(kind=kind, label=label, first=first, count=count,
            offset_bits=offset_bits, anchor_bits=anchor_bits, width=width,
            byte_offset=len(packed), bytes=len(data)))
        packed.extend(data); first += count
    assert first == len(manifest['cases']) == 3671 and len(packed) == 9200
    packed.extend(bytes(3))  # Every lookup reads four immutable bytes, including last.
    for family in families:
        for index in range(family['count']):
            bit = index * family['width']; at = family['byte_offset'] + bit // 8
            word = int.from_bytes(packed[at:at + 4], 'little') >> (bit % 8)
            offset = word & ((1 << family['offset_bits']) - 1)
            anchor = word >> family['offset_bits'] & ((1 << family['anchor_bits']) - 1)
            i = family['first'] + index
            assert offset.to_bytes(2, 'little') + bytes((anchor,)) == original[i * 3:i * 3 + 3]
    manifest['case_layout'] = families
    manifest['case_map_bytes'] = len(packed)
    manifest['case_guard_bytes'] = 3
    for name, raw in (('catalog.bin', bind(old / 'catalog.bin')), ('roles.bin', bind(old / 'roles.bin')),
                      ('case-map.bin', bytes(packed))):
        path = out / name; path.write_bytes(raw); bind(path)
    path = out / 'catalog.json'
    path.write_text(json.dumps(manifest, separators=(',', ':')) + '\n'); bind(path)
    lines = ['.section .progmem.data.PO_NativeTaggedCatalog_Data,"a",@progbits',
             '.global PO_NativeTaggedCatalog_Data', 'PO_NativeTaggedCatalog_Data:',
             f'.incbin "{out / "catalog.bin"}"',
             '.section .progmem.data.PO_NativePackedGlyph_Cases,"a",@progbits',
             '.global PO_NativePackedGlyph_Cases', 'PO_NativePackedGlyph_Cases:']
    for f in families:
        label = 'PO_NativePackedGlyph_' + f['label']
        lines += [f'.global {label}', f'{label}:',
                  f'.incbin "{out / "case-map.bin"}",{f["byte_offset"]},{f["bytes"]}']
    lines += ['.byte 0,0,0', '.section .progmem.data.PO_NativeTaggedCatalog_Roles,"a",@progbits',
              '.global PO_NativeTaggedCatalog_Roles', 'PO_NativeTaggedCatalog_Roles:',
              f'.incbin "{out / "roles.bin"}"', '.global PO_NativeTaggedCatalog_CaseCount',
              '.set PO_NativeTaggedCatalog_CaseCount,3671']
    path = out / 'catalog.S'; path.write_text('\n'.join(lines) + '\n'); bind(path)
    for path in (Path(__file__), ROOT / 'src/NativePackedGlyphCase.s', ROOT / 'src/NativePackedGlyphCase.h'):
        bind(path)
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    result = dict(passed=True, component_only=True, compiler=args.compiler, case_count=3671,
        families=families, case_map_bytes=len(packed), case_guard_bytes=3,
        original_case_map_bytes=len(original), saved_case_bytes=len(original) - len(packed),
        glyph_bytes=13410, role_bytes=24, catalog_runtime_bytes=13410 + 24 + len(packed),
        all_offsets_and_anchors_exact=True, glyph_and_color_role_bytes_unchanged=True,
        AVR_selector_verified=False, full_application_fit_verified=False, ship_eligible=False,
        goal_complete=False, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS packed cases', args.compiler, len(packed), 'bytes; saved', len(original) - len(packed), flush=True)


if __name__ == '__main__': main()
