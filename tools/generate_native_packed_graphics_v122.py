"""Losslessly pack three immutable fight lookup maps; preserve their public ABI."""
from pathlib import Path
import json
import struct
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    previous = ROOT / 'build/native-complete-graphics-avr-v121'
    bind(previous / 'graphics.elf')
    _, symbols = load(previous / 'graphics.elf')
    flash = bind(previous / 'graphics.bin')
    choices = json.loads(bind(ROOT / 'build/native-solo-mac-font-v71/choices.json'))
    relocation = json.loads(bind(previous / 'relocations.json'))
    by_class = {}
    for choice in choices:
        by_class.setdefault(choice['class_id'], []).append(choice)
    vectors = {}
    roots = {}
    for glyph, rows in sorted(by_class.items()):
        rows = sorted(rows, key=lambda row: row['fine'])
        assert [r['fine'] for r in rows] == list(range(8))
        records = []
        for row in rows:
            pc = row['pc'] if row['dual'] else relocation[str(row['pc'])]
            assert 0 < pc < 32768 and 0 <= row['x'] < 32
            records.append((pc, row['x']))
        key = rows[0]['width'], tuple(records)
        if key not in vectors:
            vectors[key] = f'po_packed_solo_vector_{len(vectors)}'
        roots[glyph] = vectors[key]
    solo = ['.section .native_solo_map,"a",@progbits',
            '.global po_native_solo_classes', '.set po_native_solo_classes,243',
            '.global po_native_solo_roots', 'po_native_solo_roots:']
    solo += [' .word ' + roots.get(glyph, '0') for glyph in range(244)]
    for (width, records), label in vectors.items():
        solo += [label + ':', f' .byte {width}']
        for even, odd in zip(records[::2], records[1::2]):
            # Keep both PCs byte-aligned. Their spare high bits carry each
            # origin's low bit; one shared byte carries the two high nibbles.
            raw = bytes((even[0] & 255, (even[0] >> 8) | ((even[1] & 1) << 7),
                         (even[1] >> 1) | ((odd[1] >> 1) << 4),
                         odd[0] & 255, (odd[0] >> 8) | ((odd[1] & 1) << 7)))
            assert (raw[0] | ((raw[1] & 127) << 8), ((raw[2] & 15) << 1) | (raw[1] >> 7)) == even
            assert (raw[3] | ((raw[4] & 127) << 8), (raw[2] >> 3 & 30) | (raw[4] >> 7)) == odd
            solo += [' .byte ' + ','.join(map(str, raw))]

    edge = ROOT / 'build/native-fight-edge-font-v74'
    edge_locations = json.loads(bind(edge / 'locations.json'))
    edge_functions = json.loads(bind(edge / 'functions.json'))
    edge_ids = {f['pc']: i for i, f in enumerate(edge_functions)}
    assert len(edge_ids) == 219 and max(edge_ids.values()) < 256
    edge_map = ['.section .native_edge_map,"a",@progbits',
                '.global po_native_edge_contrast', 'po_native_edge_contrast:',
                ' .byte ' + ','.join(map(str, edge_locations['contrasts'])),
                '.global po_native_edge_roots', 'po_native_edge_roots:',
                ' .byte ' + ','.join(str(edge_ids[pc]) for pc in edge_locations['roots']),
                '.global po_native_edge_PC_table', 'po_native_edge_PC_table:']
    edge_map += [f' .word pm(po_native_edge_draw_{i})' for i in range(len(edge_functions))]
    referee = ROOT / 'build/native-referee-font-v76'
    old_referee_map = bind(referee / 'map.s').decode()
    prefix, old_sources = old_referee_map.split('po_native_referee_sources:\n')
    packed = bytearray()
    address = symbols['po_native_referee_sources']
    for match in range(14):
        row = [struct.unpack_from('<Hb', flash, address + match * 66 + i * 3) for i in range(22)]
        base = row[0][0]
        assert all(record == base + i for i, (record, x) in enumerate(row))
        raw = bytearray(struct.pack('<H', base))
        origins = [x + (8 if i < 11 else 24) for i, (record, x) in enumerate(row)]
        assert all(0 <= value < 16 for value in origins)
        for even, odd in zip(origins[::2], origins[1::2]):
            raw.append(even | (odd << 4))
        assert len(raw) == 13
        for i, expected in enumerate(row):
            x = ((raw[2 + i // 2] >> (4 * (i & 1))) & 15) - (8 if i < 11 else 24)
            assert (int.from_bytes(raw[:2], 'little') + i, x) == expected
        packed += raw
    referee_map = prefix + 'po_native_referee_sources:\n .byte ' + ','.join(map(str, packed)) + '\n'

    def transform(name, old, new):
        original = ROOT / 'src' / name
        text = bind(original).decode()
        assert text.count(old) == 1, name
        return text.replace(old, new)

    old = ''' mov r24,r22
 lsl r24
 add r24,r22
 add r30,r24
 adc r31,r1
 lpm r19,Z+
 lpm r23,Z+
 lpm r0,Z'''
    new = ''' /* Two PC15/origin5 records share one byte of origin nibbles. */
 mov r24,r22
 lsr r24
 mov r25,r24
 lsl r24
 lsl r24
 add r24,r25
 add r30,r24
 adc r31,r1
 sbrc r22,0
 rjmp .Lpacked_solo_odd
 lpm r19,Z+
 lpm r23,Z+
 lpm r24,Z
 rjmp .Lpacked_solo_decode
.Lpacked_solo_odd:
 adiw r30,2
 lpm r24,Z+
 lpm r19,Z+
 lpm r23,Z
 swap r24
.Lpacked_solo_decode:
 mov r25,r23
 lsl r25
 rol r24
 andi r24,31
 mov r0,r24
 andi r23,127
.Lpacked_solo_store:'''
    solo_lookup = transform('NativeSoloMacLookup.s', old, new)
    bad = '.Lsolo_bad:\n clr r24\n ret\n'
    assert solo_lookup.count(bad) == 1
    solo_lookup = solo_lookup.replace(bad, '')
    guard = ' tst r25\n brne .Lsolo_bad\n'
    assert solo_lookup.count(guard) == 1
    solo_lookup = solo_lookup.replace(guard, ''' tst r25
 breq .Lpacked_solo_entry
.Lsolo_bad:
 clr r24
 ret
.Lpacked_solo_entry:
''')
    edge_lookup = transform('NativeFightEdgeLookup.s', '''.Ledge_index:
 lsl r24
 rol r25
 ldi r30,lo8(po_native_edge_roots)
 ldi r31,hi8(po_native_edge_roots)
 add r30,r24
 adc r31,r25
 lpm r24,Z+
 lpm r25,Z''', '''.Ledge_index:
 /* Root byte selects one of219 calibrated PCs. */
 ldi r30,lo8(po_native_edge_roots)
 ldi r31,hi8(po_native_edge_roots)
 add r30,r24
 adc r31,r25
 lpm r24,Z
 clr r25
 lsl r24
 rol r25
 ldi r30,lo8(po_native_edge_PC_table)
 ldi r31,hi8(po_native_edge_PC_table)
 add r30,r24
 adc r31,r25
 lpm r24,Z+
 lpm r25,Z''')
    referee_lookup = transform('NativeRefereeLookup.s', ''' ldi r25,66
 mul r20,r25
 ldi r30,lo8(po_native_referee_sources)
 ldi r31,hi8(po_native_referee_sources)
 add r30,r0
 adc r31,r1
 clr r1
 mov r24,r18
 lsl r24
 add r24,r18
 add r30,r24
 adc r31,r1
 lpm r18,Z+
 lpm r19,Z+
 lpm r22,Z''', ''' /* Profile13: baseID16 followed by22 signed-origin nibbles. */
 ldi r25,13
 mul r20,r25
 ldi r30,lo8(po_native_referee_sources)
 ldi r31,hi8(po_native_referee_sources)
 add r30,r0
 adc r31,r1
 clr r1
 lpm r24,Z+
 lpm r25,Z+
 mov r22,r18
 lsr r22
 add r30,r22
 adc r31,r1
 lpm r22,Z
 sbrc r18,0
 swap r22
 andi r22,15
 subi r22,8
 cpi r18,11
 brlo .Lpacked_referee_origin
 subi r22,16
.Lpacked_referee_origin:
 add r24,r18
 adc r25,r1
 movw r18,r24''')

    replacements = {}
    for original_name, new_name, text in (
        ('complete-solo-map.s', 'PackedSoloMap.s', '\n'.join(solo) + '\n'),
        ('NativeSoloMacLookup.s', 'PackedSoloLookup.s', solo_lookup),
        ('NativeFightEdgeLookup.s', 'PackedEdgeLookup.s', edge_lookup),
        ('NativeRefereeLookup.s', 'PackedRefereeLookup.s', referee_lookup)):
        path = out / new_name
        path.write_text(text)
        bind(path)
        replacements[original_name] = path
    edge_path, ref_path = out / 'PackedEdgeMap.s', out / 'PackedRefereeMap.s'
    edge_path.write_text('\n'.join(edge_map) + '\n')
    ref_path.write_text(referee_map)
    bind(edge_path)
    bind(ref_path)
    bind(Path(__file__))
    result = []
    for source in sources:
        if source == edge / 'map.s':
            source = edge_path
        elif source == referee / 'map.s':
            source = ref_path
        else:
            source = replacements.get(source.name, source)
        result.append(source)
    return result
