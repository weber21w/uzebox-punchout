#!/usr/bin/env python3
"""Execute original/private FG matchers with actual SPI, keys and boundaries."""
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
ARENA, INDEX, KEY = 0x200, 0x600, 0x800
OUTPUT, SCRATCH = ARENA + 307, ARENA + 349


def synthetic(count, phase, chain=False, short=False):
    canonical = bytes((count, 0, 0)) + b''.join(bytes((1, i * 3 & 255, 0, i % 9 * 4)) for i in range(count))
    query = bytes((88, phase)) + canonical
    if short:entries = [bytes((1, 0, 0, 1, 0, 0, 0))]
    elif chain:
        wrong = bytearray(canonical);wrong[4] ^= 1
        entries = [bytes(wrong), canonical]
    else:entries = [canonical]
    offsets, cursor = [], 26
    for entry in entries:
        offsets.append(cursor);cursor += 5 + len(entry)
    vector_at = cursor
    payload = bytes((255,)) + b''.join(struct.pack('<HB', i + 1, 248 + i) for i in range(8))
    blob = bytearray(vector_at + 25)
    struct.pack_into('<H', blob, 24, offsets[0])
    for i, entry in enumerate(entries):
        at = offsets[i]
        blob[at:at + 5 + len(entry)] = struct.pack('<HHB', offsets[i + 1] if i + 1 < len(entries) else 0, vector_at, len(entry)) + entry
    blob[vector_at:] = payload
    image = bytearray(131072);image[69632:69632 + len(blob)] = blob
    state = struct.pack('<I7H4B', 69632, len(blob), 1, 26, vector_at, 100, len(entries), 0, 8, 0, 77, 0)
    return bytes(image), state, query


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'prepared', 'trace', 'output'):parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    out = args.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        if expected is not None and str(path) in bindings:
            assert bindings[str(path)] == expected
            return path.read_bytes()
        raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for path, digest in value['source_bindings'].items():
            if path in bindings:assert bindings[path] == digest, path
            else:bind(path, digest)
        return value

    targets = []
    for folder, name in ((args.baseline, 'PO_NativeForegroundVector_Find'), (args.prepared, 'PO_NativeForegroundStream_Find')):
        report(folder / 'validation.json')
        elf = folder / 'renderer.elf';bind(elf)
        program, symbols = load(elf);flash = bind(folder / 'renderer.bin').ljust(65536, b'\0')
        assert len(flash) == 65536 and name in symbols
        targets.append((name, program, symbols, flash))
    traced = report(args.trace / 'validation.json')
    assert traced['actual_foreground_query_keys_payloads_and_clocks_observed'] and traced['AVR_code_unchanged']
    rng = random.Random(0x46913201)
    images, unique, corpus = {}, set(), []
    for field in traced['fields']:
        match = field['match']
        if match not in images:images[match] = bind(ROOT / f'build/native-immutable-reuse-allocated-v113/fight-{match:02}.bin')
        for preparation in field['reuse']:
            for q in preparation['foreground_queries']:
                identity = q['index_namespace'], q['key']
                if identity in unique:continue
                unique.add(identity)
                assert q['return_mask'] and q['index_error'] == 0
                state = bytes.fromhex(q['index_namespace']) + bytes((77, 0))
                corpus.append(('captured', images[match], state, bytes.fromhex(q['key'])))
    assert corpus
    cases = list(corpus)
    for _ in range(512):
        _, image, state, key = rng.choice(corpus)
        key = bytearray(key)
        key[rng.randrange(len(key))] ^= 1 << rng.randrange(8)
        cases.append(('key-fuzz', image, state, bytes(key)))
    for count in range(1, 62):
        for phase in (0, 7):
            cases.append(('all-key-lengths', *synthetic(count, phase)))
        cases.append(('bucket-collision', *synthetic(count, 0, chain=True)))
        cases.append(('end-region-fallback', *synthetic(count, 0, short=True)))
    _, base_image, base_state, base_key = corpus[0]
    for length in (0, 1, 2, 8, 9, 249, 250):
        cases.append(('key-length-guard', base_image, base_state, (base_key + bytes(250))[:length]))
    for offset, value in ((12, 0), (14, 0), (16, 65535), (18, 0), (18, 17), (21, 1), (21, 2), (21, 3)):
        state = bytearray(base_state)
        state[offset:offset + (2 if offset < 18 else 1)] = value.to_bytes(2 if offset < 18 else 1, 'little')
        cases.append(('index-guard', base_image, bytes(state), base_key))
    if args.smoke:
        cases = corpus[:3] + [c for c in cases if c[0] == 'all-key-lengths'][::20] + cases[-15:]
    counts, stacks, clocks = Counter(), Counter(), []
    digest = hashlib.sha256()

    def execute(target, image, state, key, interruption=None, null=None):
        name, program, symbols, flash = target
        mem = bytearray(65536)
        ds, de = (symbols[k] & 65535 for k in ('__data_start', '__data_end'))
        mem[ds:de] = flash[symbols['__data_load_start']:symbols['__data_load_start'] + de - ds]
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');mem[0x22] = 0xb5
        mem[ARENA - 1:ARENA + 433] = b'\xa5' * 434
        mem[INDEX:INDEX + 22] = state
        mem[KEY:KEY + 307] = b'\xa5' * 307;mem[KEY:KEY + len(key)] = key
        for n, value in (('po_epoch', state[20]), ('po_native_prepare_open', 1), ('po_native_source_front', 1)):
            mem[symbols[n] & 65535] = value
        bus = CacheSPI(bytearray(image), mem)
        final, seen = {}, False

        def inject():
            nonlocal seen
            if interruption is not None and not seen and len(bus.reads) >= interruption:
                seen = True
                mem[symbols['po_epoch'] & 65535] = (state[20] + 1) & 255

        def read(at, t):
            value = bus.read(at, t);inject();return value

        def write(at, value, t):
            bus.write(at, value, t);inject()

        parameters = {24: INDEX & 255, 25: INDEX >> 8, 22: KEY & 255, 23: KEY >> 8,
                      20: len(key) & 255, 21: len(key) >> 8, 18: OUTPUT & 255, 19: OUTPUT >> 8}
        if null is not None:parameters[null] = parameters[null + 1] = 0
        regs = {r: rng.randrange(256) for r in (*range(2, 18), 28, 29)};regs.update(parameters)
        _, cost, _, writes, reads = run(program, symbols[name], mem, 0, 0, 0, 0, registers=regs,
            registers_out=final, flash=flash, hardware_stack=True, io_read=read, io_write=write, max_steps=1000000)
        assert final[1] == 0 and all(final[r] == regs[r] for r in (*range(2, 18), 28, 29)), (name, 'ABI')
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        allowed = set(range(0x20, 0x60)) | set(range(ds, symbols['__bss_end'] & 65535)) | set(range(0xd00, 4352))
        allowed |= set(range(INDEX, INDEX + 22)) | set(range(OUTPUT, OUTPUT + 24))
        if name == 'PO_NativeForegroundStream_Find':allowed |= set(range(SCRATCH, SCRATCH + 34))
        read_allowed = allowed | set(range(KEY, KEY + 307))
        assert set(writes) <= allowed and set(reads) <= read_allowed, (name, set(writes) - allowed, set(reads) - read_allowed)
        assert bytes(mem[KEY:KEY + len(key)]) == key and mem[ARENA - 1] == mem[ARENA + 432] == 165
        assert not bus.stores and bytes(bus.image) == image
        assert bus.port & 16 and bus.pending is None and bus.pending_store is None
        stack = [at for at in writes if at >= 0xd00]
        stacks[name] = max(stacks[name], 4352 - min(stack) if stack else 0)
        if interruption is not None:assert seen and not final[24] and mem[INDEX + 21] == 3
        observable = bytes(mem[INDEX:INDEX + 22]), bytes(mem[ARENA:ARENA + 349]), bytes(mem[ARENA + 383:ARENA + 432])
        return final[24], observable, cost, len(bus.reads)

    def compare(kind, image, state, key, interruption=None, null=None):
        old = execute(targets[0], image, state, key, interruption, null)
        new = execute(targets[1], image, state, key, interruption, null)
        assert old[:2] == new[:2], (kind, len(key), 'C/ASM state/result mismatch', old[0], new[0], state.hex(), key.hex())
        if interruption is not None:assert old[1][1][307:331] == new[1][1][307:331] == b'\xa5' * 24
        counts[kind] += 1
        digest.update(repr((kind, key, state, new[:2])).encode())
        clocks.append(dict(kind=kind, key_bytes=len(key), original=old[2], coalesced=new[2],
                           saved=old[2] - new[2], original_reads=old[3], coalesced_reads=new[3]))

    for number, (kind, image, state, key) in enumerate(cases):
        compare(kind, image, state, key)
        if (number + 1) % 128 == 0:print('PASS coalesced foreground queries', number + 1, flush=True)
    for null in (24, 22, 18):compare('null-argument', base_image, base_state, base_key, null=null)
    for count in (1, 2, 3, 7, 16, 32):
        for epoch in (77, 255):
            state = bytearray(base_state);state[20] = epoch
            compare('SPI-epoch-interruption', base_image, bytes(state), base_key, interruption=count)
    for path in (Path(__file__), ROOT / 'tools/generate_native_fg_coalesced_v132.py',
                 ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/native_cache_spi.py'):
        bind(path)
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, component_only=True, prototype_only=True, ship_eligible=False, goal_complete=False,
                 smoke_only=args.smoke, actual_original_and_coalesced_AVR_and_kernel_SPI=True,
                 exact_returns_index_state_outputs_and_private_arena_metadata=True,
                 only_new_scratch349_to382_may_differ=True, SPI_read_boundaries_and_counts_may_change=True,
                 source_images_unchanged_and_no_SPI_writes=True, caller_ABI_zero_register_stack_and_bounds_verified=True,
                 cases=sum(counts.values()), counts=dict(counts), captured_unique_queries=len(corpus),
                 maximum_stack_bytes=dict(stacks), clocks=clocks, result_sha256=digest.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('PASS coalesced foreground differential', dict(counts), 'stack', dict(stacks), flush=True)


if __name__ == '__main__':
    main()
