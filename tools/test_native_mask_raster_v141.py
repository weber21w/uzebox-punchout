#!/usr/bin/env python3
"""Execute timed compressed output, dynamic SPI, stack controls and relocations."""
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
from generate_native_mask_raster_v141 import source, schedule, literals, palette, receive_count
from native_pair_row_v140 import semantic_row
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativeMaskRaster_Active'


def header(row):
    return bytes(sum(bool(row[g * 8 + i]) << i for i in range(8)) for g in range(15))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = p.parse_args();out = ROOT / f'build/native-mask-raster-{args.compiler}-v141'
    out.mkdir(parents=True, exist_ok=True);output = out / 'validation.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    corpus = json.loads(bind(ROOT / 'build/native-pair-row-corpus-v140.json'));assert corpus['passed']
    for name, h in corpus['source_bindings'].items():bind(name, h)
    asm = ROOT / 'src/NativeMaskRaster.s';assert bind(asm).decode() == source()
    bind(ROOT / 'src/NativeMaskRaster.h')
    obj = out / 'active.o';elf = out / 'active.elf';binary = out / 'active.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c', str(asm), '-o', str(obj)], check=True)
    harness = out / 'harness.s';harness.write_text('''
.section .text.mask_harness,"ax",@progbits
.global mask_harness
mask_harness:
 call mask_start
 ret
mask_start:
 .rept 15
 ld r17,-Z
 push r17
 .endr
 rjmp PO_NativeMaskRaster_Active
''')
    ho = out / 'harness.o'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-c', str(harness), '-o', str(ho)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--gc-sections,-e,mask_harness',
                    str(obj), str(ho), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    for path in (obj, harness, ho, elf):bind(path)
    raw_code = bind(binary);program, names = load(elf)
    sections = elf_sections(bind(elf));assert all(not sections.get(k, (0, b''))[1] for k in ('.data', '.bss', '.noinit'))
    rng = random.Random(0x46914101);digest = hashlib.sha256();counts = Counter();rx_hist = Counter()
    minimum_gap = 999999;max_stack = 0;cycles_seen = set()
    base_mem = bytearray((i * 37 + 19) & 255 for i in range(65536));base_mem[0x5f] &= 127

    def execute(row, colors, label, program=program, names=names, src=0x900, rx=0xb00, pal=0x100, base=0xffe7):
        nonlocal minimum_gap, max_stack
        assert len(row) == 120 and len(colors) == 16
        masks = header(row);data = literals(row);nrx = receive_count(masks)
        mem = bytearray(base_mem);mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');mem[0x22] &= ~16
        mem[src:src + 15 + len(data)] = masks + data;mem[pal:pal + 256] = palette(colors)
        payload = rng.randbytes(76);image = bytearray(131072)
        for i, value in enumerate(payload):image[(base + i) & 131071] = value
        before = bytes(mem);bus = TimedSPI(image, mem)
        bus.phase = 4;bus.address = (base + 1) & 131071;bus.reads = [base];bus.incoming = payload[0];bus.last_write = -17
        regs = {r: rng.randrange(256) for r in range(32)}
        regs.update({1: 0, 2: colors[0], 3: 0, 4: 255, 6: 64, 7: 4, 16: 15,
                     24: rx & 255, 25: rx >> 8, 26: (src + 15) & 255, 27: (src + 15) >> 8,
                     29: pal >> 8, 30: (src + 15) & 255, 31: (src + 15) >> 8})
        videos = [];start = [];end = [];sps = []
        def write(at, value, clock):
            bus.write(at, value, clock)
            if at == 0x28:videos.append((clock, value))
        def instruction(pc, clock, r, memory):
            if pc == names[ENTRY]:start.append(clock)
            if pc == names['PO_NativeMaskRaster_Return']:end.append(clock + 4)
            sps.append(memory[0x5d] | memory[0x5e] << 8)
        final = {}
        _, clocks, _, writes, reads = run(program, names['mask_harness'], mem, 0, 0, 0, 0,
            registers=regs, registers_out=final, preserved_registers=(), hardware_stack=True,
            io_read=bus.read, io_write=write, instruction_hook=instruction, max_steps=5000)
        assert len(start) == len(end) == 1 and end[0] - start[0] == 1463, (label, start, end)
        indices = []
        for i, value in enumerate(row):
            a, b = value & 15, value >> 4
            indices.extend((a, b) if i % 2 == 0 else (b, a))
        expected = [(start[0] + 18 + 6 * i, colors[v]) for i, v in enumerate(indices)] + [(start[0] + 1453, 0)]
        assert videos == expected, (label, next(((i, a, b) for i, (a, b) in enumerate(zip(videos, expected)) if a != b), ('length', len(videos))))
        assert bus.pending is None and not bus.port & 16
        assert bus.reads == [(base + i) & 131071 for i in range(nrx)]
        assert mem[rx:rx + nrx] == payload[:nrx] and final[24] | final[25] << 8 == rx + nrx
        assert final[26] | final[27] << 8 == src + 15 + len(data)
        assert final[29] == pal >> 8 and final[16] == 0 and final[1] == 0
        assert all(final[r] == regs[r] for r in (*range(2, 5), *range(6, 16), 18, 19))
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        # Normal --relax can turn CALL followed by RET into a tail JMP. The
        # standalone harness retains its2-byte return frame; the joint may not.
        peak = 4351 - min(sps);assert peak in (15, 17), peak
        stack = set(range(4352 - peak, 4352))
        want_reads = Counter(range(src, src + 15 + len(data))) + Counter(stack) + Counter({0x4e: nrx})
        for value in data:want_reads[pal + value] += 1;want_reads[pal + ((value >> 4 | value << 4) & 255)] += 1
        assert Counter(reads) == want_reads, (label, 'RAM/IO read count')
        assert Counter(writes) == Counter(stack) + Counter(range(rx, rx + nrx)) + Counter({0x28: 241, 0x4e: nrx - 1})
        allowed = stack | set(range(rx, rx + nrx)) | {0x28, 0x4e}
        guarded = bytearray(before)
        for at in allowed:guarded[at] = mem[at]
        assert mem == guarded and mem[src:src + 15 + len(data)] == masks + data
        minimum_gap = min(minimum_gap, bus.minimum_read_gap)
        max_stack = max(max_stack, 4351 - min(sps));cycles_seen.add(end[0] - start[0])
        counts[label] += 1;rx_hist[nrx] += 1
        digest.update(row);digest.update(bytes(colors));digest.update(bytes(v for _, v in videos));digest.update(payload[:nrx])

    for i in range(256):execute(bytes((j + i) & 255 for j in range(120)), list(rng.randbytes(16)), 'all256_pair_codes_at_all120_positions')
    for index in range(15):
        for mask in range(256):
            row = bytearray(120)
            for bit in range(8):
                if mask >> bit & 1:row[index * 8 + bit] = rng.randrange(1, 256)
            execute(row, list(rng.randbytes(16)), 'all256_bitmap_values_at_all15_positions')
        print('PASS timed mask position', index, args.compiler, flush=True)
    for count in range(121):
        row = bytearray(120)
        for at in rng.sample(range(120), count):row[at] = rng.randrange(1, 256)
        execute(row, list(rng.randbytes(16)), 'all_literal_counts_including_dense_rows')
    for src, rx, pal, spi in ((0x8f7, 0xaf3, 0x300, 0), (0x9f1, 0xbef, 0x100, 0x1fff0), (0x7ff, 0x9f7, 0x500, 0x10000)):
        execute(bytes(rng.randrange(256) for _ in range(120)), list(rng.randbytes(16)), 'SRAM_palette_SPI_boundaries', src=src, rx=rx, pal=pal, base=spi)
    old = json.loads(bind(ROOT / 'build/native-framebuffer-palette-v47/validation.json'))
    supply = json.loads(bind(ROOT / 'build/native-mask-supply-v141.json'));assert supply['passed']
    for name, h in supply['source_bindings'].items():bind(name, h)
    worst_profiles = {p['match']: p for p in supply['profiles']}
    for profile in corpus['profiles']:
        match = profile['match'];raw = bind(ROOT / f'build/native-framebuffer-palette-v47/paired-rows-{match:02}.bin')
        colors = json.loads(bind(ROOT / f'build/native-palette-hash-v48/palette-{match:02}.json'))['colors']
        for index, phase in profile['AVR_samples']:
            row, semantic = semantic_row(raw[index * 448:(index + 1) * 448], colors, old['cases'][match]['blue'], phase)
            for mode in (0, 1):execute(row, [c[mode] for c in semantic] + [0] * (16 - len(semantic)), 'historical_normal_tired_all_profiles_phases')
        index, phase = worst_profiles[match]['worst']
        row, semantic = semantic_row(raw[index * 448:(index + 1) * 448], colors, old['cases'][match]['blue'], phase)
        assert receive_count(header(row)) == worst_profiles[match]['minimum_received']
        for mode in (0, 1):execute(row, [c[mode] for c in semantic] + [0] * (16 - len(semantic)), 'historical_minimum_acquisition_rows_normal_tired')
    previous = ROOT / f'build/native-public-core-graphics-{args.compiler}-v137'
    command = json.loads(bind(previous / 'public-core-command.json'))
    command = [a.replace(str(previous / 'public-core.map'), str(out / 'core-plus-mask.map'))
                .replace(str(previous / 'public-core.elf'), str(out / 'core-plus-mask.elf')) for a in command]
    command[command.index('-lc'):command.index('-lc')] = ['-Wl,-u,' + ENTRY, '-Wl,-u,mask_harness', str(obj), str(ho)]
    subprocess.run(command, check=True)
    cf = out / 'joint-command.json';cf.write_text(json.dumps(command, indent=2) + '\n');bind(cf)
    joint = out / 'core-plus-mask.elf';joint_sections = map_sections(out / 'core-plus-mask.map');bind(out / 'core-plus-mask.map');bind(joint)
    jp, jn = load(joint)
    for mask in range(256):
        row = bytes(rng.randrange(1, 256) if mask >> (i % 8) & 1 else 0 for i in range(120))
        execute(row, list(rng.randbytes(16)), 'actual_joint_relocated_handlers', program=jp, names=jn)
    assert sum(s['bytes'] for s in joint_sections) < 61440
    for name in ('generate_native_mask_raster_v141.py', Path(__file__).name, 'test_native_packet_raster.py',
                 'pose_avr_test_cpu.py', 'avr_tools.py', 'audit_native_row_memo_fit.py', 'build_native_row_memo_packed.py'):
        bind(ROOT / 'tools' / name)
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    value = dict(passed=True, component_only=True, compiler=args.compiler, seed=0x46914101,
                 cases=dict(counts), total_cases=sum(counts.values()), standalone_text_bytes=len(raw_code),
                 actual_custom_ABI_and_exact_memory_IO_counts=True, uniform6_cycle_pixel_spacing=True,
                 active_call_cycles=1463, first_pixel_callback=18, black_callback=1453,
                 palette_bytes=256, maximum_receive_bytes=76, stack_masks=15, wrapper_peak_stack=max_stack,
                 minimum_SPI_read_gap=minimum_gap, receive_count_histogram=dict(sorted(rx_hist.items())),
                 pure_ASM_no_full120byte_row_expansion=True, both_normal_tired_semantics_preserved=True,
                 public_core_plus_mask_flash=sum(s['bytes'] for s in joint_sections), joint_sections=joint_sections,
                 actual_joint_relocated_templates_executed=True, source_from_host=True,
                 live_next_row_supply_verified=False, full_application_fit_verified=False,
                 physical_video_verified=False, field469_verified=False, whole_bout_pacing_verified=False,
                 production_selected=False, ship_eligible=False, goal_complete=False,
                 result_sha256=digest.hexdigest(), source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS direct mask raster', args.compiler, sum(counts.values()), 'cases; RX', min(rx_hist), max(rx_hist), flush=True)


if __name__ == '__main__':main()
