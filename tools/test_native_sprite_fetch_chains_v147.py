#!/usr/bin/env python3
"""Check multi-sprite prerender ordering, including eight slots without dummy FE."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

from pose_avr_test_cpu import load, run
from test_native_sprite_fetch_v147 import oracle

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args(); folder = ROOT / f'build/native-sprite-fetch-{args.compiler}-v147'
    bindings = {}

    def bind(path):
        path = Path(path).resolve(); raw = path.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
        assert bindings.get(str(path), sha) == sha; bindings[str(path)] = sha
        return raw

    proof = json.loads(bind(folder / 'validation.json')); assert proof['passed']
    targets = []
    for name in ('fetch.elf', 'diagnostic64.elf'):
        path = folder / name; bind(path); targets.append(load(path))
    rng = random.Random(0x46914702); digest = hashlib.sha256(); counts = Counter(); cycles = Counter()
    base = bytearray((i * 37 + 19) & 255 for i in range(65536)); base[0x5d:0x5f] = (4351).to_bytes(2, 'little')

    def execute(oam, indices, h, state, table8, target):
        program, names = targets[target]
        mem = bytearray(base); mem[0x900:0xa00] = oam
        mem[0x800:0x800 + len(indices)] = bytes(indices)
        mem[0x600:0x60f] = b'\x00\x09\x00\x08\x00\x00' + bytes((len(indices), rng.randrange(256), h, state, 1, 9, 17, 25, table8))
        before = bytes(mem); expected = oracle(oam, indices, 0, h, state, [1, 9, 17, 25], table8, True)[1]
        final = {}
        result, clock, _, writes, reads = run(program, names['PO_NativeSpriteFetch_PreRender'], mem, 0, 0, 0, 0,
            registers={24: 0, 25: 6}, registers_out=final, hardware_stack=True)
        assert result == expected and final[1] == 0 and mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        stack = {at for at in writes if 0x10f7 <= at < 0x1100}
        assert set(writes) == stack
        allowed = set(range(0x600, 0x60f)) | set(range(0x800, 0x800 + len(indices))) | stack
        allowed.update(0x900 + 4 * i + j for i in indices for j in range(4))
        assert set(reads) <= allowed
        guarded = bytearray(before)
        for at in stack: guarded[at] = mem[at]
        assert mem == guarded
        digest.update(bytes((len(indices), h, state, table8, target, expected)))
        digest.update(bytes(oam)); counts['diagnostic_relocated' if target else 'unit'] += 1; cycles[clock] += 1
        return result

    for i in range(2048):
        count = i % 9; indices = sorted(rng.sample(range(64), count)); oam = bytearray(rng.randbytes(256))
        for index in indices:
            oam[index * 4] = rng.randrange(224, 240)
            oam[index * 4 + 1] = rng.choice((251, 252, 253, 254, 255, rng.randrange(256)))
        execute(oam, indices, (8, 16)[i % 2], i % 4, (i // 2) % 2, i % 2)
    for state in range(4):
        for count in (7, 8):
            for last_fd in (False, True):
                oam = bytearray([255]) * 256
                for i in range(count): oam[4 * i:4 * i + 4] = bytes((224 if last_fd else 239, 253, 0, i * 8))
                oam[4 * (count - 1)] = 239 if last_fd else 224
                for target in range(2):
                    result = execute(oam, list(range(count)), 16, state, 0, target)
                    assert result == ((state & 1) | (0 if count == 8 and last_fd else 2))
                    counts['targeted_FD_FE_dummy_cases'] += 1
    for path in (Path(__file__), ROOT / 'tools/test_native_sprite_fetch_v147.py', ROOT / 'tools/pose_avr_test_cpu.py'):
        bind(path)
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha
    result = dict(passed=True, component_only=True, compiler=args.compiler, seed=0x46914702,
        cases=dict(counts), total_cases=sum(counts[k] for k in ('unit', 'diagnostic_relocated')),
        multi_sprite_prerender_ordering=True, full8_slot_high_FD_preserved=True,
        seven_slot_dummy_high_FE_preserved=True, zero_record_pointer_ignored=True,
        exact_memory_and_read_bounds=True, cycle_histogram=dict(sorted(cycles.items())), max_cycles=max(cycles),
        diagnostic64KiB_is_functional_only=True, full_application_fit_verified=False,
        production_selected=False, ship_eligible=False, goal_complete=False,
        result_sha256=digest.hexdigest(), source_bindings=bindings)
    (folder / 'prerender-chains.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS prerender chains', args.compiler, result['total_cases'], 'cases;max', max(cycles), flush=True)


if __name__ == '__main__': main()
