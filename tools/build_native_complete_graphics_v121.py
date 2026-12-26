#!/usr/bin/env python3
"""Relocate all NR54 legacy draw dependencies and link the graphics together.

This is an executable graphics component, not the game or a shipping image.
The real 60 KiB application limit still applies to the complete application.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import struct
import subprocess

from avr_tools import tool
from native_independent_codec import decode, encode
from native_independent_payloads import payloads
from pose_avr_test_cpu import load, run
from test_native_mac_composite_rows import REGS

ROOT = Path(__file__).resolve().parents[1]
ALLOCATED = ROOT / 'build/native-immutable-reuse-allocated-v113'
SOLO = ROOT / 'build/native-solo-mac-font-v71'
EDGE = ROOT / 'build/native-fight-edge-font-v74'
REFEREE = ROOT / 'build/native-referee-font-v76'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or actual == expected, path
        assert bindings.get(str(path), actual) == actual, path
        bindings[str(path)] = actual
        return raw

    def save(name, value):
        path = out / name
        path.write_text(json.dumps(value, indent=2) + '\n')
        bind(path)

    allocation = json.loads(bind(ALLOCATED / 'validation.json'))
    assert allocation['passed'] and allocation['image_ABI'] == 'PN54'
    choices = json.loads(bind(SOLO / 'choices.json'))
    models = json.loads(bind(ROOT / 'build/native-fight-row-gaps-v70/pure-Mac-templates.json'))
    golden = {}
    for path in (ROOT / 'build/native-components-avr-v42/Playable.elf',
                 ROOT / 'build/native-extended-rows-v55/extension.elf',
                 SOLO / 'solo.elf', EDGE / 'edge.elf', REFEREE / 'referee.elf'):
        bind(path)
        code, _ = load(path)
        # Their calibration .text selectors overlap. Only drawing sections
        # above 4400 are used in this golden executable union.
        golden.update({pc: instruction for pc, instruction in code.items() if pc >= 4400})

    entries = set()
    recipes = set()
    images = []
    inventories = []
    for case in allocation['cases']:
        match = case['match']
        image = bind(ALLOCATED / f'fight-{match:02}.bin', case['sha256'])
        layout = json.loads(bind(ALLOCATED / f'fight-{match:02}.json'))
        for name in ('command_front', 'command_back'):
            address = layout['fixed_addresses'][name]
            assert not any(image[address:address + 1520]), 'Unexpected initialized command PCs'
        reuse = layout['native_field_reuse']
        for slot in range(2):
            address = reuse['address'] + slot * reuse['slot_bytes']
            assert image[address:address + reuse['slot_bytes']] == b'IF01' + bytes(828)
        segments = layout['native_row_lookup']['segments']
        assert len(segments) == 1
        segment = segments[0]
        stream = image[segment['address']:segment['address'] + segment['bytes']]
        assert hashlib.sha256(stream).hexdigest() == layout['native_row_lookup']['stream_sha256']
        blank = int.from_bytes(stream[16:18], 'little')
        entries.add(blank * 2)
        recipes.add(((blank, 0),))
        row_count = 0
        physical_pcs = set()
        for at, size, count in payloads(stream):
            for row in decode(stream[20 + at:20 + at + size], count):
                row_count += 1
                if row['draws']:
                    # Same byte-wrapped crop16 -> crop8 conversion as Actor_Decode.
                    recipes.add(tuple((pc, (x + 8) & 255) for pc, x in row['draws']))
                for pc, _ in row['draws']:
                    entries.add(pc * 2)
                    physical_pcs.add(pc)
        inventories.append(dict(match=match, payloads=len(payloads(stream)),
                                decoded_rows=row_count, unique_draw_PCs=len(physical_pcs), blank=blank))
        images.append((match, image, layout, segment, stream))
    entries.update(c['pc'] * 2 for c in choices if not c['dual'])
    needed = set()
    pending = list(entries)
    indirect = set()
    while pending:
        pc = pending.pop()
        if pc in needed:
            continue
        assert pc in golden, ('missing executable dependency', pc)
        needed.add(pc)
        op, operands, width, target = golden[pc]
        if op == 'ijmp':
            # Existing dual A entries explicitly tail-dispatch the B PC in r25:r24.
            assert golden[pc - 2][:2] == ('movw', ['r30', 'r24'])
            indirect.add(pc)
            continue
        assert op not in ('icall', 'eicall', 'eijmp', 'reti')
        if op == 'ret':
            continue
        if op in ('jmp', 'rjmp'):
            assert target is not None
            pending.append(target)
            continue
        if op in ('call', 'rcall') or op.startswith('br'):
            assert target is not None
            pending.append(target)
        pending.append(pc + width)
        if op in ('sbrc', 'sbrs', 'sbic', 'sbis', 'cpse'):
            pending.append(pc + width + golden[pc + width][2])
    assert len(entries) == 1296 and len(indirect) == 71
    source = ['.section .native_complete_legacy_font,"ax",@progbits',
              '.global po_native_complete_legacy_start', 'po_native_complete_legacy_start:']
    for pc in sorted(needed):
        op, operands, width, target = golden[pc]
        if pc in entries:
            source += [f'.global po_native_complete_legacy_{pc:x}', f'po_native_complete_legacy_{pc:x}:']
        source.append(f'.Lcomplete_{pc:x}:')
        if op in ('call', 'jmp'):
            source.append(f' .word {"0x940e" if op == "call" else "0x940c"},pm(.Lcomplete_{target:x})')
        elif op in ('rcall', 'rjmp') or op.startswith('br'):
            source.append(f' {op} .Lcomplete_{target:x}')
        else:
            source.append(' ' + op + (' ' + ','.join(operands) if operands != [''] else ''))
    source += ['.global po_native_complete_legacy_end', 'po_native_complete_legacy_end:']
    legacy = out / 'complete-legacy.s'
    legacy.write_text('\n'.join(source) + '\n')
    bind(legacy)
    # Every legacy literal in the solo map becomes a real linker relocation.
    old_map = bind(SOLO / 'map.s').decode()

    def map_word(match):
        pc = int(match[1])
        if not pc:
            return match[0]
        assert pc * 2 in entries
        return f' .word pm(po_native_complete_legacy_{pc * 2:x})'

    new_map = re.sub(r'^ \.word (\d+)$', map_word, old_map, flags=re.M)
    map_path = out / 'complete-solo-map.s'
    map_path.write_text(new_map)
    bind(map_path)
    sources = [legacy, map_path, SOLO / 'font.s', EDGE / 'font.s', EDGE / 'map.s',
               REFEREE / 'font.s', REFEREE / 'map.s']
    sources += [ROOT / 'src' / name for name in (
        'NativeSoloMacLookup.s', 'NativeFightEdgeLookup.s', 'NativeRefereeLookup.s', 'NativeRefereeClip.s')]
    locations = {'.native_complete_legacy_font': 0x800, '.native_solo_font': 0x8000,
                 '.native_solo_map': 0xd000, '.native_solo_bridge': 0x7144,
                 '.native_edge_font': 0x7200, '.native_edge_map': 0xe800,
                 '.native_referee_font': 0x9600, '.native_referee_map': 0xc000,
                 '.native_referee_bridge': 0x7e80}
    for path in sources:
        bind(path)
    elf, binary = out / 'graphics.elf', out / 'graphics.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-x', 'assembler-with-cpp',
                    '-Wl,--relax,-e,PO_NativeSoloMac_Select',
                    *[f'-Wl,--section-start={name}={at:#x}' for name, at in locations.items()],
                    *map(str, sources), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(elf)
    flash = bind(binary).ljust(65536, b'\0')
    program, symbols = load(elf)
    relocation = {pc // 2: symbols[f'po_native_complete_legacy_{pc:x}'] // 2 for pc in entries}
    assert all(0 < pc < 16384 for pc in relocation.values())
    legacy_bytes = symbols['po_native_complete_legacy_end'] - symbols['po_native_complete_legacy_start']
    assert legacy_bytes == sum(golden[pc][2] for pc in needed) == 24354
    sections = []
    header = subprocess.check_output([tool('avr-objdump'), '-h', str(elf)], text=True)
    for line in header.splitlines():
        match = re.match(r'\s*\d+\s+(\S+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)', line)
        if match and (match[1] == '.text' or match[1] in locations):
            name, size, at = match[1], int(match[2], 16), int(match[4], 16)
            if size:
                sections.append(dict(name=name, address=at, bytes=size))
    for left, right in zip(sorted(sections, key=lambda s: s['address']),
                           sorted(sections, key=lambda s: s['address'])[1:]):
        assert left['address'] + left['bytes'] <= right['address']
    assert max(s['address'] + s['bytes'] for s in sections) <= 61440
    save('relocations.json', {str(k): v for k, v in sorted(relocation.items())})

    image_cases = []
    for match, image, layout, segment, stream in images:
        rewritten = bytearray(stream)
        struct.pack_into('<H', rewritten, 16, relocation[int.from_bytes(stream[16:18], 'little')])
        allowed = {16, 17}
        for at, size, count in payloads(stream):
            rows = decode(stream[20 + at:20 + at + size], count)
            updated = [dict(row, draws=[(relocation[pc], x) for pc, x in row['draws']]) for row in rows]
            raw = encode(updated)
            assert len(raw) == size
            # Only the encoded drawing-PC words may change, never coordinates,
            # source IDs, flags, graph edges, offsets or record lengths.
            before_raw = stream[20 + at:20 + at + size]
            offsets = list(before_raw[:count]) + [size]
            for begin, end, row in zip(offsets, offsets[1:], rows):
                flags = before_raw[begin]
                operand = begin + 1 + (3 if flags & 1 else 0) + (2 if flags & 32 else 0)
                for pc, x in row['draws']:
                    allowed.update((20 + at + operand, 20 + at + operand + 1))
                    operand += 3
            rewritten[20 + at:20 + at + size] = raw
        assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(stream, rewritten)))
        new_image = bytearray(image)
        new_image[segment['address']:segment['address'] + len(rewritten)] = rewritten
        assert len(new_image) == 131072
        assert all(a == b or segment['address'] <= i < segment['address'] + len(stream)
                   for i, (a, b) in enumerate(zip(image, new_image)))
        layout['native_row_lookup']['stream_sha256'] = hashlib.sha256(rewritten).hexdigest()
        layout['native_row_lookup']['program_PC_relocations'] = 'relocations.json'
        layout['sha256'] = hashlib.sha256(new_image).hexdigest()
        path = out / f'fight-{match:02}.bin'
        path.write_bytes(new_image)
        bind(path)
        save(f'fight-{match:02}.json', layout)
        image_cases.append(dict(match=match, sha256=layout['sha256'],
                                changed_bytes=sum(a != b for a, b in zip(image, new_image)),
                                free_bytes=layout['free_bytes']))

    rng = random.Random(0x46912101)
    counts = Counter()
    checksum = hashlib.sha256()
    trace = set()
    indirect_targets = set()
    peak = 0

    def draw(code, start, regs, original, expected_points=None, capture=False):
        nonlocal peak
        mem = bytearray(original)
        final = {}

        def instruction(pc, clocks, r, memory):
            trace.add(pc)
            if pc in indirect:
                target = 2 * (r[30] | r[31] << 8)
                assert target in entries
                indirect_targets.add(target)

        _, clocks, _, writes, reads = run(
            code, start, mem, 0, 0, 0, 0, registers=regs, registers_out=final,
            flash=flash, hardware_stack=True, max_steps=2000,
            instruction_hook=instruction if capture else None)
        assert clocks == 77, (start, clocks)
        allowed_clobbers = (21, 26, 27, 30, 31)
        assert all(final[r] == regs[r] for r in range(32) if r not in allowed_clobbers), (start, 'ABI')
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        pixels = {at for at in writes if 0x900 <= at < 0xb00}
        assert set(writes) <= pixels | set(range(0x1000, 4352)) | {0x5d, 0x5e}
        stack = [at for at in writes if at >= 0x1000]
        peak = max(peak, 4352 - min(stack) if stack else 0)
        if expected_points is not None:
            expected = bytearray(original[0x900:0xb00])
            for x, color in expected_points:
                expected[x] = color
            assert mem[0x900:0xb00] == expected
            assert pixels == {0x900 + x for x, color in expected_points}
        return bytes(mem[0x900:0xb00]), tuple(sorted(pixels)), clocks

    def fixture(trial, x=0, b=None):
        mem = bytearray(rng.randbytes(65536))
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
        regs = {r: rng.randrange(256) for r in range(32)}
        regs.update({r: ((134 if trial & 1 and color == 0 else color)
                         if trial < 2 else rng.randrange(256)) for color, r in REGS.items()})
        regs.update({1: 0, 3: 0, 4: 0, 5: 9, 28: (0x900 + x) & 255, 29: (0x900 + x) >> 8})
        if b:
            pc, bx = b
            regs.update({24: pc & 255, 25: pc >> 8, 23: bx})
        return mem, regs

    for recipe in sorted(recipes):
        for trial in range(4):
            mem, regs = fixture(trial, recipe[0][1], recipe[1] if len(recipe) > 1 else None)
            old = draw(golden, recipe[0][0] * 2, regs, mem, capture=True)
            remapped = dict(regs)
            if len(recipe) > 1:
                pc = relocation[recipe[1][0]]
                remapped.update({24: pc & 255, 25: pc >> 8})
            new = draw(program, relocation[recipe[0][0]] * 2, remapped, mem)
            assert old == new, recipe
            checksum.update(repr((recipe, trial, new)).encode())
            counts['physical_old_new_pixel_ABI'] += 1
    assert trace == needed and indirect <= trace
    assert indirect_targets == {recipe[1][0] * 2 for recipe in recipes if len(recipe) > 1}
    print('PASS complete physical draw relocation', dict(counts), flush=True)

    for choice, model in zip(choices, models):
        assert (choice['class_id'], choice['fine']) == (model['class_id'], model['fine'])
        mem = bytearray(65536)
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
        final = {}
        run(program, symbols['PO_NativeSoloMac_Select'], mem, 0, 0, 0, 0,
            registers={24: choice['class_id'], 25: 0, 22: choice['fine'], 20: 0, 21: 6},
            registers_out=final, flash=flash, hardware_stack=True)
        pc = choice['pc'] if choice['dual'] else relocation[choice['pc']]
        assert final[24] == 1 and mem[0x600:0x605] == struct.pack('<HBBB', pc, choice['x'], choice['width'], choice['dual'])
        counts['actual_relocated_Mac_LPM_lookup'] += 1
        for trial in range(4):
            mem, regs = fixture(trial, choice['x'], (pc, choice['x']) if choice['dual'] else None)
            points = [(x, regs[REGS[color]]) for x, color, lookup in model['points']]
            assert not any(lookup for x, color, lookup in model['points'])
            start = symbols['PO_NativeSoloMac_Entry'] if choice['dual'] else pc * 2
            result = draw(program, start, regs, mem, points)
            checksum.update(repr((choice['class_id'], choice['fine'], trial, result)).encode())
            counts['Mac_original_model_pixel_ABI'] += 1
    print('PASS all relocated Mac lookup and pixels', dict(counts), flush=True)

    # The edge and referee sections remain at their original calibrated
    # addresses. Check actual bytes rather than assuming linker invariance.
    fixed = json.loads(bind(ROOT / 'build/native-sparse-renderer-avr-v119/validation.json'))
    old_flash = bind(ROOT / 'build/native-sparse-renderer-avr-v119/renderer.bin')
    for section in fixed['sections']:
        if section['name'] in locations and section['name'] != '.native_solo_map':
            at, size = section['load_address'], section['bytes']
            assert old_flash[at:at + size] == flash[at:at + size], section['name']
    for function in json.loads(bind(EDGE / 'functions.json')):
        for trial in range(4):
            mem, regs = fixture(trial)
            regs[18] = 255
            result = draw(program, function['pc'] * 2, regs, mem, function['points'])
            checksum.update(repr(('edge', function['pc'], trial, result)).encode())
            counts['edge_original_model_pixel_ABI'] += 1

    def selector(name, args):
        mem = bytearray(65536)
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
        regs = {r: (r * 19 + 71) & 255 for r in range(32)}
        regs[1] = 0
        regs.update(args)
        final = {}
        _, clocks, _, writes, reads = run(
            program, symbols[name], mem, 0, 0, 0, 0, registers=regs, registers_out=final,
            flash=flash, hardware_stack=True)
        assert all(final[r] == regs[r] for r in (*range(2, 18), 28, 29)) and final[1] == 0
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        assert set(writes) <= {0x5d, 0x5e} | set(range(0x600, 0x605))
        return final, mem

    edge_locations = json.loads(bind(EDGE / 'locations.json'))
    for match in range(14):
        contrast = edge_locations['contrasts'][match]
        for scroll in range(256):
            for bank in range(4):
                for fine in range(8):
                    expected = edge_locations['blank']
                    if 160 <= scroll < 176:
                        index = (contrast * 16 + scroll - 160) * 8 + fine
                        expected = edge_locations['roots'][index]
                    elif 176 <= scroll < 184:
                        index = 256 + ((contrast * 4 + bank) * 8 + scroll - 176) * 8 + fine
                        expected = edge_locations['roots'][index]
                    final, _ = selector('PO_NativeFightEdge_Select', {24: match, 22: 80 + fine, 20: scroll, 18: bank})
                    assert final[24] | final[25] << 8 == expected
                    counts['actual_linked_edge_LPM_lookup'] += 1
        print('PASS linked edge selectors', match, flush=True)

    ref_choices = json.loads(bind(REFEREE / 'choices.json'))
    ref_models = json.loads(bind(ROOT / 'build/native-referee-representation-audit-v74/models.json'))
    for match in range(14):
        for choice in ref_choices:
            final, mem = selector('PO_NativeReferee_Select',
                                  {24: choice['class_id'], 25: 0, 22: choice['fine'], 20: match, 18: 0, 19: 6})
            root = symbols['po_native_referee_sources'] + match * 66
            if choice['spi']:
                source = flash[root + choice['heavy'] * 3:root + choice['heavy'] * 3 + 3]
                expected = source + bytes((64, 1))
            else:
                expected = struct.pack('<HbBB', choice['value'], choice['x'], choice['span'], 0)
            assert final[24] == 1 and mem[0x600:0x605] == expected
            counts['actual_linked_referee_LPM_lookup'] += 1
    for choice, model in zip(ref_choices, ref_models):
        if choice['spi']:
            continue
        for limit in range(65):
            skipped = sum(x - model['left'] >= limit for x, color in model['points'])
            final, _ = selector('PO_NativeReferee_BridgePC', {24: skipped})
            bridge = final[24] | final[25] << 8
            expected_bridge = symbols[f'po_native_referee_a_{skipped}'] if skipped < 3 else symbols['po_native_referee_a_generic']
            assert bridge * 2 == expected_bridge
            counts['actual_linked_clipping_bridge_lookup'] += 1
            for trial in range(2):
                mem, regs = fixture(trial, choice['x'])
                mem[0x600:0x605] = struct.pack('<HbBB', choice['value'], choice['x'], choice['span'], 0)
                final = {}
                run(program, symbols['PO_NativeReferee_Clip'], mem, 0, 0, 0, 0,
                    registers={24: 0, 25: 6, 22: limit}, registers_out=final,
                    flash=flash, hardware_stack=True)
                assert final[24] == skipped
                assert mem[0x600:0x605] == struct.pack('<HbBB', choice['value'] + skipped, choice['x'], min(choice['span'], limit), 0)
                pc = choice['value'] + skipped
                regs.update({18: 255, 19: 183, 20: 23, 23: 2 * (skipped - 3) if skipped >= 3 else regs[23],
                             24: pc & 255, 25: pc >> 8})
                points = [(x, color) for x, color in model['points'] if x - model['left'] < limit]
                result = draw(program, bridge * 2, regs, mem, points)
                checksum.update(repr(('referee', choice['class_id'], choice['fine'], limit, trial, result)).encode())
                counts['referee_clipped_original_model_pixel_ABI'] += 1
        if choice['fine'] == 7:
            print('PASS linked referee glyph', choice['class_id'], flush=True)

    for path in (Path(__file__), ROOT / 'tools/native_independent_codec.py',
                 ROOT / 'tools/native_independent_payloads.py', ROOT / 'tools/pose_avr_test_cpu.py',
                 ROOT / 'tools/test_native_mac_composite_rows.py'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE')).hexdigest()
    assert release == 'd3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea'
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    result = dict(passed=True, component_only=True, ship_eligible=False, goal_complete=False,
                  compiler=subprocess.check_output([tool('avr-gcc'), '--version'], text=True).splitlines()[0],
                  profiles=14, capacity=131072, image_ABI='PN54', reuse_format='IF01',
                  legacy_entry_points=len(entries), legacy_instructions=len(needed), legacy_font_bytes=legacy_bytes,
                  physical_row_recipes=len(recipes), indirect_tail_dispatch_sites=len(indirect),
                  observed_indirect_targets=len(indirect_targets), executed_legacy_instructions=len(trace),
                  all_legacy_entry_points_relocated=True, all_indirect_B_targets_relocated=True,
                  all_static_legacy_instructions_executed=True,
                  images_and_Mac_map_relocated_together=True, only_metadata_drawing_PC_bytes_changed=True,
                  initial_command_buffers_empty_and_reuse_slots_invalid=True,
                  no_other_SPI_bytes_changed=True, all_original_input_images_unchanged=True,
                  original_model_Mac_edge_and_clipped_referee_pixels_verified=True,
                  physical_metadata_old_new_pixels_and_write_masks_verified=True, row_clocks=77,
                  linker_relaxation_enabled=True, absolute_CALL_JMP_widths_preserved=True,
                  sections=sections, allocated_graphics_component_bytes=sum(s['bytes'] for s in sections),
                  highest_load_end=max(s['address'] + s['bytes'] for s in sections),
                  maximum_draw_stack_bytes=peak, cases=dict(counts), result_sha256=checksum.hexdigest(),
                  image_cases=image_cases, inventory=inventories, release_sha256=release,
                  new_release=False, game_renderer_kernel_audio_not_linked=True,
                  complete_application_fit_verified=False, current_field469_and_whole_bout_verified=False,
                  perfect_1_to_1_Mac_mechanics_verified=False, full_preparation_deadline_verified=False,
                  source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS complete linked graphics:', result['allocated_graphics_component_bytes'],
          'bytes;', dict(counts), '; game not integrated', flush=True)


if __name__ == '__main__':
    main()
