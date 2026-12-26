#!/usr/bin/env python3
"""Compare linked C/ASM FG64 finish, malformed data, epochs and alignment."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct

from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
INDEX, KEY, SP = 0x600, 0x800, 4351


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'prepared', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        if str(path) in bindings and expected is not None:
            assert bindings[str(path)] == expected
            return path.read_bytes()
        raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    targets = []
    for folder, name in ((args.baseline, 'PO_NativeForegroundFixed_Finish'),
                         (args.prepared, 'PO_NativeForegroundStream_Finish')):
        report = json.loads(bind(folder / 'validation.json'));assert report['passed']
        for path, digest in report['source_bindings'].items():
            if path in bindings:assert bindings[path] == digest, path
            else:bind(path, digest)
        elf = folder / 'renderer.elf';bind(elf)
        program, symbols = load(elf)
        targets.append((name, program, symbols, bind(folder / 'renderer.bin').ljust(65536, b'\0')))

    # Execute the actual inline multiply sequence for every unsigned16 input.
    _, program, symbols, flash = targets[1]
    align_digest = hashlib.sha256();costs = set()
    for delta in range(65536):
        final = {}
        _, cost, _, writes, reads = run(program, symbols['PO_NativeForegroundStream_Align25Begin'],
            bytearray(256), 0, 0, 0, 0, registers={22: delta & 255, 23: delta >> 8},
            stop_pc=symbols['PO_NativeForegroundStream_Align25End'], registers_out=final,
            flash=flash, max_steps=32)
        product = final[19] | final[24] << 8
        assert product == delta * 23593 & 65535 and (product < 2622) == (delta % 25 == 0), delta
        assert final[1] == 0 and not writes and not reads
        align_digest.update(product.to_bytes(2, 'little'));costs.add(cost)
    print('PASS all65536 linked unsigned16 alignment cases', sorted(costs), flush=True)

    rng = random.Random(0x46913301)
    base = struct.pack('<I7H4B', 69632, 1000, 1, 26, 100, 100, 1, 0, 8, 0, 77, 0)
    key = bytes((88, 0, 1, 0, 0, 1, 0, 0, 0))
    raw = bytes((255,)) + b''.join(struct.pack('<HB', i + 1, 248 + i) for i in range(8))
    cases = []

    def add(kind, state=base, query=key, payload=raw, at=100, arena=0x200, fault=None):
        cases.append((kind, bytes(state), bytes(query), bytes(payload), at, arena, fault))

    for phase in range(8):
        for arena in (0x200, 0x2a0, 0x400):
            for x in (9, 15, 16, 88, 232, 239):
                q = bytearray(key);q[:2] = bytes((x, phase))
                add('phase-placement-arena', query=q, arena=arena)
    for mask in range(256):add('all-masks', payload=bytes((mask,)) + raw[1:])
    for _ in range(512):
        p = bytearray(raw)
        for _ in range(rng.randrange(1, 5)):
            p[rng.randrange(25)] ^= 1 << rng.randrange(8)
        add('payload-fuzz', payload=p)
    for offset, values in ((12, (0, 1, 8, 65535)), (16, (0, 100, 65535)),
                           (18, (0, 1, 16, 17, 255)), (21, (1, 2, 3, 255))):
        for value in values:
            s = bytearray(base);width = 2 if offset < 18 else 1
            s[offset:offset + width] = value.to_bytes(width, 'little')
            add('decoder-state-guard', state=s)
    for x, phase in ((0, 0), (8, 0), (240, 0), (255, 0), (88, 8), (88, 255)):
        q = bytearray(key);q[:2] = bytes((x, phase));add('decoder-key-guard', query=q)
    for at in (0, 99, 101, 124, 125, 949, 950, 975, 1000, 65535):
        add('vector-offset-guard', at=at)
    # Logical/physical/bank/17-bit edge conditions; always write fixture bytes
    # inside the image, allowing ReadChecked itself to reject invalid spans.
    for address, size, vector in ((65511, 1000, 0), (65512, 1000, 0),
                                  (131047, 1000, 0), (131048, 1000, 0),
                                  (131072, 1000, 0), (0xffffffff, 1000, 0),
                                  (69632, 24, 0), (69632, 25, 0), (69632, 26, 1)):
        s = bytearray(base);s[:6] = struct.pack('<IH', address, size)
        s[10:12] = struct.pack('<H', vector)
        add('physical-span-guard', state=s, at=vector)
    for epoch in (77, 255):
        s = bytearray(base);s[20] = epoch
        for count in (1, 2, 7, 24, 25):add('read-epoch-fault', state=s, fault=('read', count))
        for site in ('decode-entry', 'decode-return'):
            add('decode-epoch-fault', state=s, fault=(site, 0))
            bad = bytearray(raw);bad[1:3] = b'\xff\xff'
            add('invalid-decode-epoch-fault', state=s, payload=bad, fault=(site, 0))
    counts, stacks, clocks = Counter(), Counter(), []
    result_digest = hashlib.sha256()

    def execute(target, case):
        kind, state, query, payload, at, arena, fault = case
        name, program, symbols, flash = target
        output, scratch = arena + 307, arena + 349
        mem = bytearray(65536)
        ds, de = (symbols[n] & 65535 for n in ('__data_start', '__data_end'))
        mem[ds:de] = flash[symbols['__data_load_start']:symbols['__data_load_start'] + de - ds]
        mem[0x5d:0x5f] = SP.to_bytes(2, 'little');mem[0x22] = 0xb5
        mem[arena - 1:arena + 433] = b'\xa5' * 434
        mem[INDEX:INDEX + 22] = state;mem[KEY:KEY + len(query)] = query
        for n, v in (('po_epoch', state[20]), ('po_native_prepare_open', 1), ('po_native_source_front', 1)):
            mem[symbols[n] & 65535] = v
        image = bytearray(131072);address = int.from_bytes(state[:4], 'little') + at
        if 0 <= address <= len(image) - 25:image[address:address + 25] = payload
        original_image = bytes(image);bus = CacheSPI(image, mem)
        seen = False;decode_return = None

        def inject():
            nonlocal seen
            if not seen:
                seen = True;mem[symbols['po_epoch'] & 65535] = (state[20] + 1) & 255

        def read(address, t):
            value = bus.read(address, t)
            if fault and fault[0] == 'read' and len(bus.reads) >= fault[1]:inject()
            return value

        def write(address, value, t):
            bus.write(address, value, t)
            if fault and fault[0] == 'read' and len(bus.reads) >= fault[1]:inject()

        def instruction(pc, t, regs, mm):
            nonlocal decode_return
            if not fault:return
            sp = mm[0x5d] | mm[0x5e] << 8
            if pc == symbols['PO_NativeForegroundFixed_Decode']:
                decode_return = (((mm[sp + 1] << 8) | mm[sp + 2]) * 2, sp + 2)
                if fault[0] == 'decode-entry':inject()
            if decode_return == (pc, sp) and fault[0] == 'decode-return':inject()

        regs = {r: rng.randrange(256) for r in (*range(2, 18), 28, 29)}
        regs.update({24: INDEX & 255, 25: INDEX >> 8, 22: KEY & 255, 23: KEY >> 8,
                     20: at & 255, 21: at >> 8, 18: output & 255, 19: output >> 8})
        final = {}
        _, cost, _, writes, reads = run(program, symbols[name], mem, 0, 0, 0, 0, registers=regs,
            registers_out=final, flash=flash, hardware_stack=True, instruction_hook=instruction,
            io_read=read, io_write=write, max_steps=100000)
        assert final[1] == 0 and all(final[r] == regs[r] for r in (*range(2, 18), 28, 29)), (name, 'ABI')
        assert mem[0x5d:0x5f] == SP.to_bytes(2, 'little')
        allowed = set(range(0x20, 0x60)) | set(range(ds, symbols['__bss_end'] & 65535))
        allowed |= set(range(0xd00, SP + 1)) | set(range(INDEX, INDEX + 22)) | set(range(output, output + 24))
        if name == 'PO_NativeForegroundStream_Finish':allowed |= set(range(scratch, scratch + 49))
        assert set(writes) <= allowed and set(reads) <= allowed | set(range(KEY, KEY + len(query))), (name, kind, set(writes) - allowed)
        assert mem[arena - 1] == mem[arena + 432] == 165 and bytes(mem[KEY:KEY + len(query)]) == query
        assert not bus.stores and bytes(bus.image) == original_image
        assert bus.port & 16 and bus.pending is None and bus.pending_store is None
        stack = [x for x in writes if x >= 0xd00]
        stacks[name] = max(stacks[name], SP + 1 - min(stack) if stack else 0)
        if fault:assert seen and not final[24] and mem[INDEX + 21] == 3, (kind, name, fault)
        if not final[24]:assert mem[output:output + 24] == b'\xa5' * 24, (kind, name, 'non-atomic output')
        observable = bytes(mem[INDEX:INDEX + 22]), bytes(mem[arena:arena + 349]), bytes(mem[arena + 398:arena + 432])
        return final[24], observable, tuple(bus.reads), cost

    for number, case in enumerate(cases, 1):
        old, new = [execute(target, case) for target in targets]
        assert old[:3] == new[:3], (number, case[0], old[0], new[0], old[1][0].hex(), new[1][0].hex())
        counts[case[0]] += 1;result_digest.update(repr((case, new[:3])).encode())
        clocks.append(dict(kind=case[0], original=old[3], assembly=new[3], saved=old[3] - new[3], mask=new[0]))
        if number % 128 == 0:print('PASS direct C/ASM finish', number, flush=True)
    for path in (Path(__file__), ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/native_cache_spi.py'):
        bind(path)
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    value = dict(passed=True, component_only=True, ship_eligible=False, goal_complete=False,
                 actual_linked_C_and_ASM_finish_and_kernel_SPI=True, exhaustive_linked_alignment_cases=65536,
                 alignment_clocks=sorted(costs), alignment_sha256=align_digest.hexdigest(),
                 cases=sum(counts.values()), counts=dict(counts), maximum_stack_bytes=dict(stacks),
                 exact_returns_index_live_arena_output_and_SPI_addresses=True,
                 atomic_output_on_all_failures=True, all_injections_reached=True,
                 physical_stack_ABI_zero_register_and_arena_bounds_verified=True,
                 no_SPI_writes_or_source_mutations=True, clocks=clocks,
                 result_sha256=result_digest.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('PASS direct finish', dict(counts), dict(stacks), flush=True)


if __name__ == '__main__':main()
