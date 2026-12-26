#!/usr/bin/env python3
"""Compile physical and virtual Mac drawings together as full 77-clock A rows.

Extract palette provenance from executed calibrated instructions, rather than
flattening tired Mac colors into fixed RGB values. This is not a full game.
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
from compile_native_mac_rows import grouped_stores
from mac_row_compiler import (_emit, factor_rows, compact_layout,
                              trim_delay_ladders, rebalance_linker_relaxation)
from native_independent_codec import decode
from native_independent_payloads import payloads
from pose_avr_test_cpu import load, run
from test_native_mac_composite_rows import REGS, program_for

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT / 'build/native-complete-graphics-avr-v121'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--steps', type=int, default=12)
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

    def save(name, data):
        path = out / name
        path.write_text(json.dumps(data, indent=2) + '\n')
        bind(path)

    previous = json.loads(bind(PREVIOUS / 'validation.json'))
    assert previous['passed'] and previous['row_clocks'] == 77
    elf = PREVIOUS / 'graphics.elf'
    bind(elf)
    program, symbols = load(elf)
    flash = bind(PREVIOUS / 'graphics.bin').ljust(65536, b'\0')
    recipes = set()
    for case in previous['image_cases']:
        match = case['match']
        image = bind(PREVIOUS / f'fight-{match:02}.bin', case['sha256'])
        layout = json.loads(bind(PREVIOUS / f'fight-{match:02}.json'))
        segments = layout['native_row_lookup']['segments']
        assert len(segments) == 1
        segment = segments[0]
        stream = image[segment['address']:segment['address'] + segment['bytes']]
        recipes.add(((int.from_bytes(stream[16:18], 'little'), 0),))
        for at, size, count in payloads(stream):
            for row in decode(stream[20 + at:20 + at + size], count):
                if row['draws']:
                    recipes.add(tuple((pc, (x + 8) & 255) for pc, x in row['draws']))
    assert len(recipes) == 1530
    rng = random.Random(0x46912201)
    inverse = {v: k for k, v in REGS.items()}
    functions = []
    function_ids = {}

    def intern(points):
        left = min((p[0] for p in points), default=0)
        assert 0 <= left <= 255, ('unrepresentable byte origin', left)
        signature = tuple(sorted((x - left, color, lookup) for x, color, lookup in points))
        if signature not in function_ids:
            origin, ops, clocks = program_for(signature)
            assert origin == 0 and clocks <= 77
            function_ids[signature] = len(functions)
            functions.append(dict(points=signature, ops=ops, minimum_clocks=clocks))
        return dict(function=function_ids[signature], x=left)

    physical = []
    for recipe in sorted(recipes):
        points = {}
        lookup = None
        regs = {r: (r * 19 + 71) & 255 for r in range(32)}
        regs.update({r: color for color, r in REGS.items()})
        regs.update({1: 0, 3: 0, 4: 0, 5: 9,
                     28: recipe[0][1], 29: 9})
        if len(recipe) > 1:
            regs.update({24: recipe[1][0] & 255, 25: recipe[1][0] >> 8, 23: recipe[1][1]})
        mem = bytearray(65536)
        mem[0x100:0x200] = bytes(range(256))
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')

        def instruction(pc, cycles, r, memory):
            nonlocal lookup
            op, operands, width, target = program[pc]
            if op == 'lds' and operands[0] == 'r21':
                address = int(operands[1], 0)
                assert 0x100 <= address < 0x200
                lookup = address - 0x100
            if op not in ('std', 'st'):
                return
            destination, source = operands
            assert destination.startswith(('Y', 'X'))
            reg = 28 if destination[0] == 'Y' else 26
            offset = 0 if destination in ('Y', 'Y+', 'X', 'X+') else int(destination[2:])
            x = (r[reg] | r[reg + 1] << 8) + offset - 0x900
            register = int(source[1:])
            if register == 21:
                assert lookup is not None
                points[x] = (lookup, True)
            else:
                assert register in inverse
                points[x] = (inverse[register], False)

        _, clocks, _, writes, _ = run(program, recipe[0][0] * 2, mem, 0, 0, 0, 0,
                                      registers=regs, flash=flash, hardware_stack=True,
                                      instruction_hook=instruction)
        assert clocks == 77
        assert {x + 0x900 for x in points} == {at for at in writes if 0x900 <= at < 0xb00}
        physical.append(dict(recipe=recipe, **intern([(x, color, lookup) for x, (color, lookup) in points.items()])))
    models = json.loads(bind(ROOT / 'build/native-fight-row-gaps-v70/pure-Mac-templates.json'))
    mac = [dict(class_id=row['class_id'], fine=row['fine'], width=row['width'], **intern(row['points'])) for row in models]
    save('catalog.json', dict(functions=functions, physical=physical, Mac=mac))
    ordinary = [(i, tuple(op for op in f['ops'] if op.strip() not in ('nop', 'ret')))
                for i, f in enumerate(functions) if f['minimum_clocks'] <= 74]
    heavy = [(i, f) for i, f in enumerate(functions) if f['minimum_clocks'] > 74]
    print('EXTRACTED', len(functions), 'joint functions;', len(ordinary), 'factorable,', len(heavy), 'tight;',
          'minclocks', dict(Counter(f['minimum_clocks'] for f in functions)), flush=True)
    code, stats = _emit(grouped_stores([ops for i, ops in ordinary]), (), extended=True)
    print('EMITTED initial', stats, flush=True)
    code = factor_rows(code, min_stores=3, max_steps=args.steps, protect_register_state=True)
    print('FACTORED triples', flush=True)
    code = factor_rows(code, min_stores=2, max_steps=args.steps, helper_prefix='po_mac_pair_',
                       call_bytes=2, call_cycles=8, protect_register_state=True)
    print('FACTORED pairs', flush=True)
    code = compact_layout(code, group_bytes=6800, center_ladders=True)
    code, trim = trim_delay_ladders(code)
    code, trim['relaxation'] = rebalance_linker_relaxation(code)
    code = [re.sub(r'po_mac_row_(\d+)', lambda m: 'po_joint_row_' + str(ordinary[int(m[1])][0]), line) for line in code]
    for i, f in heavy:
        ops = [op for op in f['ops'] if op.strip() not in ('nop', 'ret')]
        code += [f'.global po_joint_row_{i}', f'po_joint_row_{i}:', *ops,
                 *([' nop'] * (77 - f['minimum_clocks'])), ' ret']
    code = [line.replace('.section .text', '.section .native_joint_mac_font,"ax",@progbits') for line in code]
    # The emitter's unused table has no entries; keep its symbols private.
    code = [line.replace('po_mac_rows', 'po_joint_unused_rows') for line in code]
    source = out / 'joint-font.s'
    source.write_text('\n'.join(code) + '\n')
    bind(source)
    target, binary = out / 'joint-font.elf', out / 'joint-font.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-x', 'assembler-with-cpp',
                    '-Wl,--relax,-e,po_joint_row_0,--section-start=.native_joint_mac_font=0x800',
                    str(source), '-o', str(target)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(target), str(binary)], check=True)
    bind(target)
    raw = bind(binary)
    new_program, new_symbols = load(target)
    locations = {i: new_symbols[f'po_joint_row_{i}'] // 2 for i in range(len(functions))}
    assert all(0 < pc < 16384 for pc in locations.values()), ('joint font exceeds A slot', len(raw))
    print('LINKED joint font', len(raw), 'bytes, previous equivalent 29788', flush=True)
    counts = Counter()
    checksum = hashlib.sha256()
    peak = 0

    def execute(code, start, regs, memory, expected):
        nonlocal peak
        mem = bytearray(memory)
        final = {}
        _, clocks, _, writes, reads = run(code, start, mem, 0, 0, 0, 0,
            registers=regs, registers_out=final, hardware_stack=True, max_steps=2000)
        assert clocks == 77, (start, clocks)
        assert mem[0x900:0xb00] == expected, (start, 'pixels')
        addresses = {at for at in writes if 0x900 <= at < 0xb00}
        assert set(writes) <= addresses | set(range(0x1000, 4352)) | {0x5d, 0x5e}
        assert all(final[r] == regs[r] for r in range(32) if r not in (21, 26, 27, 30, 31))
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        stack = [at for at in writes if at >= 0x1000]
        peak = max(peak, 4352 - min(stack) if stack else 0)
        return tuple(sorted(addresses))

    def check(row, label, old_recipe=None):
        function = functions[row['function']]
        for trial in range(4):
            mem = bytearray(rng.randbytes(65536))
            mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
            regs = {r: rng.randrange(256) for r in range(32)}
            regs.update({reg: ((134 if trial & 1 and color == 0 else color)
                               if trial < 2 else rng.randrange(256)) for color, reg in REGS.items()})
            regs.update({1: 0, 3: 0, 4: 0, 5: 9, 28: row['x'], 29: 9})
            expected = bytearray(mem[0x900:0xb00])
            addresses = set()
            for x, color, lookup in function['points']:
                expected[row['x'] + x] = mem[0x100 + color] if lookup else regs[REGS[color]]
                addresses.add(0x900 + row['x'] + x)
            actual = execute(new_program, locations[row['function']] * 2, regs, mem, expected)
            assert set(actual) == addresses
            if old_recipe:
                old_regs = dict(regs)
                old_regs.update({28: old_recipe[0][1], 29: 9})
                if len(old_recipe) > 1:
                    pc, x = old_recipe[1]
                    old_regs.update({24: pc & 255, 25: pc >> 8, 23: x})
                assert execute(program, old_recipe[0][0] * 2, old_regs, mem, expected) == actual
            checksum.update(repr((label, row, trial, bytes(expected), actual)).encode())
            counts[label] += 1

    for row in physical:
        check(row, 'physical_old_new_pixels_and_ABI', row['recipe'])
    print('PASS physical joint draws', dict(counts), flush=True)
    for row in mac:
        check(row, 'Mac_original_models_pixels_and_ABI')
    for row in physical + mac:
        row['pc'] = locations[row['function']]
    save('programs.json', dict(physical=physical, Mac=mac))
    for path in (Path(__file__), ROOT / 'tools/compile_native_mac_rows.py', ROOT / 'tools/mac_row_compiler.py',
                 ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/native_independent_codec.py',
                 ROOT / 'tools/native_independent_payloads.py', ROOT / 'tools/test_native_mac_composite_rows.py'):
        bind(path)
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    report = dict(passed=True, component_only=True, ship_eligible=False, goal_complete=False,
                  functions=len(functions), physical_recipes=len(physical), Mac_rows=len(mac),
                  joint_font_bytes=len(raw), previous_equivalent_font_bytes=29788,
                  flash_bytes_saved=29788 - len(raw), all_rows_single_A=True,
                  tight_rows=len(heavy), row_clocks=77, maximum_draw_stack_bytes=peak,
                  palette_provenance_retained=True, cases=dict(counts),
                  result_sha256=checksum.hexdigest(), compile_plan=stats, trim=trim,
                  full_graphics_images_and_maps_integrated=False, complete_application_fit_verified=False,
                  current_field469_and_whole_bout_verified=False, source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS JOINT FONT', len(raw), 'bytes;', report['flash_bytes_saved'], 'saved;', dict(counts), flush=True)


if __name__ == '__main__':
    main()
