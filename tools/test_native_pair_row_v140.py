#!/usr/bin/env python3
"""Execute linked packet expansion, exact accesses, guards, ABI and costs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import tool
from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from native_pair_row_v140 import encode, decode, semantic_row
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativePairRow_Expand'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args();out = ROOT / f'build/native-pair-row-{args.compiler}-v140'
    out.mkdir(parents=True, exist_ok=True)
    output = out / 'validation.json';output.write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    corpus = json.loads(bind(ROOT / 'build/native-pair-row-corpus-v140.json'));assert corpus['passed']
    for path, h in corpus['source_bindings'].items():bind(path, h)
    source = ROOT / 'src/NativePairRow.s';bind(source);bind(ROOT / 'src/NativePairRow.h')
    obj = out / 'row.o';elf = out / 'row.elf';binary = out / 'row.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c',
                    str(source), '-o', str(obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib',
                    '-Wl,--relax,--gc-sections,-e,' + ENTRY, str(obj), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    for path in (obj, elf):bind(path)
    code_bytes = bind(binary);sections = elf_sections(bind(elf))
    assert all(not sections.get(name, (0, b''))[1] for name in ('.data', '.bss', '.noinit'))
    program, symbols = load(elf)
    base = bytearray((i * 29 + 41) & 255 for i in range(65536))
    base[0x5f] &= 127  # Video caller's documented interrupts-disabled precondition.
    rng = random.Random(0x46914001);counts = Counter();digest = hashlib.sha256();max_stack = 0
    timings = {};rejected_cycles = Counter()

    def execute(packet, label, target=0x900, source_at=0x600, length=None, sp=4351):
        nonlocal max_stack
        n = len(packet) if length is None else length
        assert 0 <= n <= 255 and 0 <= target <= 65535 and 0 <= source_at <= 65535
        mem = bytearray(base)
        if 0x100 <= source_at and source_at + len(packet) <= 0x1100:
            mem[source_at:source_at + len(packet)] = packet
        mem[0x5d:0x5f] = sp.to_bytes(2, 'little')
        before = bytes(mem)
        ranges = (15 <= n <= 120 and 0x100 <= target and target + 120 <= 0x1100
                  and 0x100 <= source_at and source_at + n <= 0x1100
                  and (target >= source_at + n or source_at >= target + 120)
                  and target + 120 <= sp - 1 and source_at + n <= sp - 1)
        data = bytes(mem[source_at:source_at + n])
        expected = None
        if ranges:
            try:expected = decode(data)
            except ValueError:pass
        good = expected is not None
        regs = {r: rng.randrange(256) for r in range(32)}
        regs.update({1: 0, 24: target & 255, 25: target >> 8, 22: source_at & 255,
                     23: source_at >> 8, 20: n})
        final = {}
        _, clocks, _, writes, reads = run(program, symbols[ENTRY], mem, 0, 0, 0, 0,
            registers=regs, registers_out=final, hardware_stack=True, max_steps=3000)
        assert final[24] == int(good) and final[1] == 0, (label, target, source_at, n)
        assert mem[0x5d:0x5f] == sp.to_bytes(2, 'little')
        if good:
            stack = {sp, sp - 1}
            assert set(writes) == set(range(target, target + 120)) | stack
            expected_reads = Counter({0x5d: 1, 0x5e: 1, sp: 1, sp - 1: 1})
            expected_reads.update(range(source_at, source_at + n))
            if n < 120:expected_reads.update(range(source_at, source_at + 15))
            assert Counter(reads) == expected_reads, (label, 'read set')
            assert Counter(writes) == Counter(range(target, target + 120)) + Counter(stack)
            assert mem[target:target + 120] == expected, (label, 'row mismatch')
            assert mem[source_at:source_at + n] == data, (label, 'source mutation')
            wanted = bytearray(before);wanted[target:target + 120] = expected
            for at in stack:wanted[at] = mem[at]
            assert mem == wanted, (label, 'memory guard')
            max_stack = max(max_stack, 2)
            # Different nonoverlapping range order adds three guard cycles.
            want_clocks = (594 if n == 120 else 1064 + n - 15) + (3 if target < source_at else 0)
            assert clocks == want_clocks, (label, clocks, want_clocks)
            if target == 0x900 and source_at == 0x600:
                timings[n] = clocks
        else:
            assert not writes and bytes(mem) == before, (label, 'partial publication')
            assert all(at in (0x5d, 0x5e) or source_at <= at < source_at + 15 for at in reads)
            assert not any(source_at + 15 <= at < source_at + n for at in reads)
            rejected_cycles[clocks] += 1
        digest.update(label.encode());digest.update(bytes((n, int(good))))
        digest.update(target.to_bytes(2, 'little'));digest.update(source_at.to_bytes(2, 'little'))
        digest.update(clocks.to_bytes(2, 'little'));digest.update(expected or b'')
        counts[label] += 1
        return good

    # Every possible bitmap byte in every one of its fifteen positions,
    # including explicitly stored literal zero, plus both off-by-one lengths.
    for index in range(15):
        for mask in range(256):
            header = bytearray(15);header[index] = mask
            packet = bytes(header) + bytes(rng.randrange(256) for _ in range(mask.bit_count()))
            assert execute(packet, 'all_bitmap_values_at_all15_positions')
            execute(packet + b'\x00', 'extra_literal_rejects_without_output')
            if mask:execute(packet[:-1], 'missing_literal_rejects_without_output')
        print('PASS bitmap position', index, args.compiler, flush=True)
    for shift in range(256):
        assert execute(bytes((i + shift) & 255 for i in range(120)), 'all256_raw_codes_at_all120_positions')
    for count in range(121):
        row = bytearray(120)
        for at in rng.sample(range(120), count):row[at] = rng.randrange(1, 256)
        packet = encode(row);assert decode(packet) == row
        assert len(packet) == (15 + count if count < 105 else 120)
        assert execute(packet, 'all_nonzero_counts_and_raw_fallback')
        header = bytearray(15)
        for at in range(count):header[at >> 3] |= 1 << (at & 7)
        # Exercise popcount accumulation across all fifteen bytes, including
        # counts105..120 that canonical packets carry using the raw fallback.
        wrong = 16 if count == 0 else 15 + min(104, count - 1)
        execute(bytes(header) + bytes(wrong - 15), 'all_popcounts_malformed_sparse_length')
    for n in (*range(15), *range(121, 256)):
        execute(bytes(120), 'all_invalid_lengths', length=n)
    # Full high-byte domain, selected low-byte carries, both pointer arguments.
    for high in range(256):
        for low in (0, 1, 127, 255):
            address = high * 256 + low
            execute(bytes(15), 'SRAM_target_pointer_domain', target=address)
            execute(bytes(15), 'SRAM_packet_pointer_domain', source_at=address)
    for delta in range(-120, 121):
        execute(bytes(15), 'overlap_and_exact_adjacency_sparse', target=0x600 + delta)
        execute(bytes(120), 'overlap_and_exact_adjacency_raw', target=0x600 + delta)
    for sp in (0x100, 0x200, 0x2ff, 0x300, 0x301, 0x379, 0x37a, 0x37b, 0x400, 0x700, 0x10ff):
        execute(bytes(15), 'live_stack_range_and_saved_Y_guards', target=0x100, source_at=0x280, sp=sp)
    for end in (0x10fd, 0x10fe, 0x10ff, 0x1100, 0x1101):
        execute(bytes(15), 'top_SRAM_row_and_saved_Y_boundaries', target=end - 120)
        execute(bytes(15), 'top_SRAM_packet_and_saved_Y_boundaries', source_at=end - 15)

    # Execute a separately compiled public-header caller with physical stack.
    shim = out / 'uzebox.h';shim.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;\n')
    caller = out / 'api.c';caller.write_text('#include "NativePairRow.h"\n'
        'u8 api(void){return PO_NativePairRow_Expand((u8*)0x900,(const u8*)0x600,16);}\n')
    caller_obj = out / 'api.o';caller_elf = out / 'api.elf'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-I' + str(out), '-I' + str(ROOT / 'src'),
                    '-c', str(caller), '-o', str(caller_obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--relax,-e,api',
                    str(caller_obj), str(obj), '-o', str(caller_elf)], check=True)
    for path in (shim, caller, caller_obj, caller_elf):bind(path)
    api_program, api_symbols = load(caller_elf);mem = bytearray(base)
    packet = b'\x01' + bytes(14) + b'\x17';mem[0x600:0x610] = packet
    mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');final = {}
    run(api_program, api_symbols['api'], mem, 0, 0, 0, 0, registers_out=final, hardware_stack=True)
    assert final[24] == 1 and mem[0x900:0x978] == decode(packet)
    assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
    counts['compiled_public_header_C_ABI'] += 1

    historical = []
    old = json.loads(bind(ROOT / 'build/native-framebuffer-palette-v47/validation.json'))
    for profile in corpus['profiles']:
        match = profile['match'];raw = bind(ROOT / f'build/native-framebuffer-palette-v47/paired-rows-{match:02}.bin')
        colors = json.loads(bind(ROOT / f'build/native-palette-hash-v48/palette-{match:02}.json'))['colors']
        largest = 0
        for index, phase in profile['AVR_samples']:
            row, _ = semantic_row(raw[index * 448:(index + 1) * 448], colors, old['cases'][match]['blue'], phase)
            packet = encode(row);largest = max(largest, len(packet))
            assert execute(packet, 'historical_maximum_and_all_alignment_samples')
        assert largest == profile['maximum_packet_bytes']
        historical.append(dict(match=match, samples=len(profile['AVR_samples']), maximum_packet_bytes=largest))
    # Actual ordinary linker: the unchanged public gameplay core plus decoder.
    previous = ROOT / f'build/native-public-core-graphics-{args.compiler}-v137'
    command = json.loads(bind(previous / 'public-core-command.json'))
    command = [a.replace(str(previous / 'public-core.map'), str(out / 'core-plus-row.map'))
                .replace(str(previous / 'public-core.elf'), str(out / 'core-plus-row.elf')) for a in command]
    command[command.index('-lc'):command.index('-lc')] = ['-Wl,-u,' + ENTRY, str(obj)]
    subprocess.run(command, check=True)
    command_file = out / 'joint-command.json';command_file.write_text(json.dumps(command, indent=2) + '\n');bind(command_file)
    joint = out / 'core-plus-row.elf';joint_sections = map_sections(out / 'core-plus-row.map')
    joint_flash = sum(s['bytes'] for s in joint_sections);bind(out / 'core-plus-row.map')
    _, names = load(joint);text = elf_sections(bind(joint))['.text'];at = names[ENTRY] - text[0]
    assert text[1][at:at + len(code_bytes)] == code_bytes and joint_flash < 61440
    for name in ('native_pair_row_v140.py', Path(__file__).name, 'pose_avr_test_cpu.py', 'avr_tools.py',
                 'audit_native_row_memo_fit.py', 'build_native_row_memo_packed.py'):
        bind(ROOT / 'tools' / name)
    for path, h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    value = dict(passed=True, component_only=True, compiler=args.compiler, seed=0x46914001,
                 cases=dict(counts), total_cases=sum(counts.values()), code_bytes=len(code_bytes),
                 exact_C_ABI_reads_writes_bounds_and_source_immutability=True,
                 malformed_inputs_reject_before_publication=True, caller_disables_interrupts=True,
                 internal_saved_stack_bytes=max_stack, static_SRAM_bytes=0,
                 sparse_standard_pointer_cycles='1064 + literal_count', raw_standard_pointer_cycles=594,
                 reversed_pointer_order_extra_cycles=3, standard_pointer_timings=dict(sorted(timings.items())),
                 invalid_input_cycle_histogram=dict(sorted(rejected_cycles.items())),
                 historical_samples=historical, public_core_plus_decoder_flash=joint_flash,
                 public_core_plus_decoder_sections=joint_sections, joint_decoder_bytes_exact=True,
                 standalone_expand_fits156_cycle_window=False, standalone_expand_selected=False,
                 full_application_fit_verified=False, new_ROM_execution=False,
                 field469_verified=False, whole_bout_pacing_verified=False,
                 ship_eligible=False, goal_complete=False, result_sha256=digest.hexdigest(), source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS paired row ASM', args.compiler, sum(counts.values()), 'cases;', len(code_bytes), 'bytes', flush=True)


if __name__ == '__main__':main()
