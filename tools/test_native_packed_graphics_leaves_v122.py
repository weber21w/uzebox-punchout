#!/usr/bin/env python3
"""Compare packed/original lookup outputs, rejection ABI and actual AVR clocks."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random

from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--previous', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        h = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == h, path
        assert bindings.get(str(path), h) == h
        bindings[str(path)] = h
        return raw

    old = json.loads(bind(args.previous / 'validation.json'))
    new = json.loads(bind(args.prepared / 'validation.json'))
    assert old['passed'] and new['passed'] and new['packed_immutable_graphics_maps']
    targets = []
    for folder, report in ((args.previous, old), (args.prepared, new)):
        for path, h in report['source_bindings'].items():
            bind(path, h)
        elf = folder / 'graphics.elf'
        bind(elf)
        program, symbols = load(elf)
        targets.append((program, symbols, bind(folder / 'graphics.bin').ljust(65536, b'\0')))
    previous_sections = {s['name']: s for s in old['sections']}
    unchanged = 0
    for section in new['sections']:
        if section['name'].endswith('_map') or section['name'] == '.text':
            continue
        assert section == previous_sections[section['name']]
        at, size = section['address'], section['bytes']
        assert targets[0][2][at:at + size] == targets[1][2][at:at + size]
        unchanged += 1
    assert unchanged == 6
    rng = random.Random(0x46912202)
    counts = Counter()
    costs = defaultdict(list)
    digest = hashlib.sha256()

    def compare(kind, label, arguments):
        name = {'Mac': 'PO_NativeSoloMac_Select', 'edge': 'PO_NativeFightEdge_Select',
                'referee': 'PO_NativeReferee_Select'}[kind]
        registers = {r: rng.randrange(256) for r in range(32)}
        registers[1] = 0
        registers.update(arguments)
        results = []
        clocks = []
        for program, symbols, flash in targets:
            mem = bytearray([165]) * 65536
            mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
            final = {}
            _, clock, _, writes, reads = run(program, symbols[name], mem, 0, 0, 0, 0,
                registers=registers, registers_out=final, flash=flash, hardware_stack=True, max_steps=1000)
            assert final[1] == 0 and all(final[r] == registers[r] for r in (*range(2, 18), 28, 29))
            assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
            assert set(writes) <= {0x5d, 0x5e} | set(range(0x600, 0x606))
            result = final[24] | final[25] << 8 if kind == 'edge' else final[24]
            results.append((result, bytes(mem[0x5ff:0x607]), tuple(writes)))
            clocks.append(clock)
        assert results[0] == results[1], (kind, label, arguments, results)
        group = f'{kind}_{label}'
        counts[group] += 1
        costs[group].append(clocks)
        digest.update(repr((group, arguments, results[0], clocks)).encode())

    for glyph in (*range(244), 255, 256, 65535):
        for fine in (*range(8), 8, 255):
            compare('Mac', 'boundary', {24: glyph & 255, 25: glyph >> 8, 22: fine, 20: 0, 21: 6})
    for fine in range(8):
        compare('Mac', 'null', {24: 1, 25: 0, 22: fine, 20: 0, 21: 0})
    for match in range(14):
        for scroll in (0, 159, 160, 175, 176, 183, 184, 255):
            for bank in range(4):
                for fine in range(8):
                    compare('edge', 'valid', {24: match, 22: 80 + fine, 20: scroll, 18: bank})
        for glyph in range(169, 215):
            for fine in range(8):
                compare('referee', 'valid', {24: glyph, 25: 0, 22: fine, 20: match, 18: 0, 19: 6})
    for match, y, bank in ((14, 80, 0), (255, 80, 0), (0, 79, 0), (0, 88, 0), (0, 255, 0), (0, 80, 4), (0, 80, 255)):
        compare('edge', 'invalid', {24: match, 22: y, 20: 175, 18: bank})
    for glyph, fine, match, pointer in ((0, 0, 0, 0x600), (168, 0, 0, 0x600), (215, 0, 0, 0x600),
        (65535, 0, 0, 0x600), (169, 8, 0, 0x600), (169, 255, 0, 0x600),
        (169, 0, 14, 0x600), (169, 0, 255, 0x600), (169, 0, 0, 0)):
        compare('referee', 'invalid', {24: glyph & 255, 25: glyph >> 8, 22: fine, 20: match,
                                         18: pointer & 255, 19: pointer >> 8})
    for _ in range(1024):
        glyph = rng.randrange(65536)
        pointer = rng.choice((0, 0x600, 0x601))
        compare('Mac', 'fuzz', {24: glyph & 255, 25: glyph >> 8, 22: rng.randrange(256),
                              20: pointer & 255, 21: pointer >> 8})
        compare('referee', 'fuzz', {24: glyph & 255, 25: glyph >> 8, 22: rng.randrange(256),
                                   20: rng.randrange(256), 18: pointer & 255, 19: pointer >> 8})
        compare('edge', 'fuzz', {24: rng.randrange(256), 22: rng.randrange(256),
                                20: rng.randrange(256), 18: rng.randrange(256)})
    ranges = {}
    for group, times in costs.items():
        ranges[group] = dict(old_min=min(a for a, b in times), old_max=max(a for a, b in times),
                             new_min=min(b for a, b in times), new_max=max(b for a, b in times),
                             delta_min=min(b - a for a, b in times), delta_max=max(b - a for a, b in times))
    for path in (Path(__file__), ROOT / 'tools/pose_avr_test_cpu.py'):
        bind(path)
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    result = dict(passed=True, component_only=True, ship_eligible=False, actual_AVR=True,
                  cases=sum(counts.values()), counts=dict(counts), clock_ranges=ranges,
                  results_rejections_and_caller_ABI_exact=True, static_SRAM_added=0, SPI_bytes_added=0,
                  drawing_sections_byte_and_address_exact=6, physical_video_ISR_executed=False,
                  full_frame_preparation_or_bout_verified=False, result_sha256=digest.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS packed/original leaves', result['cases'], 'cases;', json.dumps(ranges), flush=True)


if __name__ == '__main__':
    main()
