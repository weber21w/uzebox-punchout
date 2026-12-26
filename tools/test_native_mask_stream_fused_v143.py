#!/usr/bin/env python3
"""Execute multirow SPI-to-next-pixels streaming with original HSYNC/APU."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import tool
from audit_native_row_memo_fit import elf_sections
from generate_native_mask_raster_v141 import literals, palette, receive_count
from native_pair_row_v140 import semantic_row
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = 'PO_NativeMaskRaster_Active'
ENTRY = 'PO_NativeMaskStreamFused_Rows'
NATIVE = ROOT / 'default/training-runtime'


def packet(row):
    assert len(row) == 120
    masks = bytes(sum(bool(row[g * 8 + i]) << i for i in range(8)) for g in range(15))
    return masks + literals(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args();out = ROOT / f'build/native-mask-stream-fused-{args.compiler}-v143'
    out.mkdir(parents=True, exist_ok=True);output = out / ('smoke.json' if args.smoke else 'validation.json')
    output.write_text('{"passed":false,"ship_eligible":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    parent = json.loads(bind(ROOT / 'build/native-mask-stream-verification-v142.json'));assert parent['passed']
    for rel in ('src/NativeMaskRaster.s', 'src/NativeMaskRaster.h', 'src/NativeMaskStreamFused.s', 'src/NativeMaskStreamFused.h'):
        bind(ROOT / rel)
    objects = []
    for name in ('NativeMaskRaster', 'NativeMaskStreamFused'):
        obj = out / (name + '.o')
        subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c',
                        str(ROOT / f'src/{name}.s'), '-o', str(obj)], check=True)
        bind(obj);objects.append(obj)
    _, shipped = load(NATIVE / 'Playable.elf');bind(NATIVE / 'Playable.elf')
    sound = bind(ROOT / 'kernel/uzeboxSoundEngineCore.s').decode();start = sound.index('.macro WAIT ')
    wait = sound[start:sound.index('.endm', start) + len('.endm')]
    kernel = bind(ROOT / 'kernel/uzeboxVideoEngineCore.s').decode()
    hsync = kernel[kernel.index('hsync_pulse:'):kernel.index('.section .text.GetVsyncFlag')]
    mode = out / 'PlayableMode';mode.mkdir(exist_ok=True)
    for name in ('videoMode.h', 'videoMode.def.h', 'mac_rows.inc', 'packed_pixels.inc'):
        path = mode / name;path.write_bytes(bind(NATIVE / 'PlayableMode' / name));bind(path)
    apu = out / '2a03_inline.s';apu.write_bytes(bind(NATIVE / '2a03_inline.s'));bind(apu)
    ref = '''
.section .text.stream_reference,"ax",@progbits
.global stream_reference
stream_reference:
1:
 rcall hsync_pulse
 dec r19
 breq 2f
 WAIT r23,800
 WAIT r23,820
 rjmp 1b
2:
 clr r1
 ret
'''
    sync_source = out / 'sync.S';sync_source.write_text('#include <avr/io.h>\n#include <defines.h>\n' + wait +
        '\n#include "2a03_inline.s"\n.section .text.PO_NativeMaskStream_Sync,"ax",@progbits\n.global hsync_pulse\n' + hsync + ref)
    sync_obj = out / 'sync.o'
    flags = ['-mmcu=atmega644', '-DF_CPU=28636360UL', '-DVIDEO_MODE=0', '-DVIDEO_MODE_PATH=PlayableMode',
             '-DSOUND_MIXER=3', '-DAUDIO_OUT_HSYNC_CYCLES=175', '-DAUDIO_OUT_VSYNC_CYCLES=66',
             '-DINTRO_LOGO=0', '-DUART=0', '-I' + str(out), '-I' + str(ROOT / 'kernel')]
    subprocess.run([tool('avr-gcc'), *flags, '-c', str(sync_source), '-o', str(sync_obj)], check=True)
    defines = []
    for line in subprocess.check_output([tool('avr-nm'), '-u', str(sync_obj)], text=True).splitlines():
        name = line.split()[-1];assert name in shipped, name
        defines.append('-Wl,--defsym=' + name + '=' + hex(shipped[name]))
    elf = out / 'stream.elf';binary = out / 'stream.bin'
    command = [tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--gc-sections,-e,' + ENTRY + ',-u,stream_reference',
               *defines, *map(str, objects), str(sync_obj), '-o', str(elf)]
    subprocess.run(command, check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    for path in (sync_source, sync_obj, elf, binary):bind(path)
    program, names = load(elf)
    rng = random.Random(0x46914201);counts = Counter();digest = hashlib.sha256();compact_digest = hashlib.sha256();peak = 0;min_gap = 999999
    total_rows = 0;streamed_rows = 0;underflows = 0;field_profiles = []
    by_slot = {s:dict(cases=0, rows=0, streamed_rows=0, underflows=0) for s in (64, 128)}
    work_clocks = set();overread_bytes = 0;overlapping_preparation_cycles = 0
    audio_addrs = {value & 65535 for name, value in names.items() if name.startswith('Apu')}
    audio_addrs.add((names['ApuNoiseLfsr'] + 1) & 65535)
    audio_addrs.update(names[n] & 65535 for n in ('po_pcm_read', 'po_pcm_div') if n in names)
    pcm_addrs = set(range(names['po_pcm'] & 65535, (names['po_pcm'] & 65535) + 76))

    def run_one(rows, colors, label, source=0x900, back=0xa00, pal=0x300, spi=0xffe7, fault_length=None, slot=128):
        nonlocal peak, min_gap, total_rows, streamed_rows, underflows, overread_bytes, overlapping_preparation_cycles
        n = len(rows);assert 1 <= n <= 255
        packets = [packet(r) for r in rows] + [bytes(15)]
        assert slot in (64, 128) and all(len(p) <= slot for p in packets[1:])
        # A complete stream is allowed only when the acquisition of each
        # current row covers its next packet; failures have an explicit test.
        gets = [receive_count(p[:15]) for p in packets[:-1]]
        failed = next((i for i, g in enumerate(gets) if g < (fault_length if fault_length is not None and i == 0 else len(packets[i + 1]))), None)
        draw_n = n if failed is None else failed + 1
        mem = bytearray((i * 13 + 71) & 255 for i in range(65536));mem[0x5f] &= 127
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');mem[0x22] = 0xb5;mem[0x25] = 1
        for name, at in names.items():
            if name.startswith('Apu'):mem[at & 65535] = rng.randrange(256)
        mem[(names['ApuNoiseLfsr'] + 1) & 65535] = 0;mem[names['sync_pulse'] & 65535] = 250
        mem[names['po_pcm_read'] & 65535] = rng.randrange(76)
        mem[names['po_pcm_div'] & 65535] = rng.randrange(1, 9)
        mem[min(pcm_addrs):max(pcm_addrs) + 1] = rng.randbytes(76)
        mem[source:source + len(packets[0])] = packets[0]
        mem[pal:pal + 256] = palette(colors)
        lengths = bytes(fault_length if fault_length is not None and i == 0 else len(packets[i + 1]) for i in range(n))
        mem[0xc00:0xc00 + n] = lengths
        image = bytearray((i * 17 + 9) & 255 for i in range(131072))
        for i, data in enumerate(packets[1:]):
            at = (spi + i * slot) & 131071
            padded = data + bytes(slot - len(data))
            for j, value in enumerate(padded):image[(at + j) & 131071] = value
        before = bytes(mem);before_image = bytes(image);bus = TimedSPI(image, mem)
        assert not set(range(pal, pal + 256)).intersection((names['sound_enabled'] & 65535, names['mixer'] & 65535))
        video = [];sync = [];audio = [];starts = [];ends = [];sp = [];fronts = [];headers = []
        received_generation = {};header_reads = 0;literal_reads = 0
        command_transfer = False;work_begins = [];work_ends = [];command_mask_ops = 0
        regs = {r: rng.randrange(256) for r in range(32)}
        regs.update({1: 0, 2: colors[0], 3: 0, 4: slot, 6: 64, 7: 4,
                     8: source & 255, 9: source >> 8, 10: back & 255, 11: back >> 8,
                     12: spi & 255, 13: spi >> 8 & 255, 18: spi >> 16, 19: n,
                     14: 0, 15: 12, 29: pal >> 8})
        def write(at, value, clock):
            nonlocal command_transfer
            if at == 0x4e:command_transfer = bus.phase < 4
            bus.write(at, value, clock)
            if at == 0x28:video.append((clock, value))
            if at == 0x25:sync.append((clock, value & 1))
        def hook(pc, clock, r, memory):
            nonlocal header_reads, literal_reads, command_mask_ops
            if pc == names['PO_NativeMaskStreamFused_WorkBegin']:work_begins.append(clock)
            if pc == names['PO_NativeMaskStreamFused_WorkEnd']:work_ends.append(clock)
            if pc == names[ACTIVE]:
                starts.append(clock);fronts.append(r[8] | r[9] << 8)
                index = len(starts) - 1;front = fronts[-1]
                assert memory[front:front + len(packets[index])] == packets[index], ('unreceived front', index)
                headers.append(bytes(memory[front:front + 15]))
            if pc == names['PO_NativeMaskRaster_Return']:
                i = len(ends);front = fronts[-1];target = back if i % 2 == 0 else source
                assert r[26] | r[27] << 8 == front + len(packets[i])
                assert r[24] | r[25] << 8 == target + gets[i]
                assert memory[0x5d] | memory[0x5e] << 8 == 4349
                ends.append(clock + 4)
            op, operands, _, _ = program[pc]
            if (op == 'ld' and operands == ['r17', '-Z']) or (op == 'push' and operands == ['r17']):
                if command_transfer:
                    assert bus.pending is not None and clock + 2 <= bus.pending[0]
                    command_mask_ops += 1
            if op == 'st' and operands == ['Z+', 'r5']:
                # These stores receive r5 from real SPDR IN instructions. The
                # generation identifies the next row being fetched, including
                # buffer reuse; stale bytes from an older row cannot satisfy it.
                received_generation[r[30] | r[31] << 8] = (len(starts), clock + 2)
            if op == 'ld' and operands == ['r17', '-Z']:
                generation = len(starts);header_reads += 1
                if generation:
                    at = ((r[30] | r[31] << 8) - 1) & 65535
                    assert at in received_generation and received_generation[at][0] == generation
                    assert received_generation[at][1] < clock
            if op == 'ld' and operands == ['r28', 'X+']:
                generation = len(starts) - 1;literal_reads += 1
                if generation:
                    at = r[26] | r[27] << 8
                    assert at in received_generation and received_generation[at][0] == generation
                    assert received_generation[at][1] < clock
            if op == 'sts' and int(operands[0], 0) == 0xb3:audio.append((clock + 2, r[int(operands[1][1:])]))
            sp.append(memory[0x5d] | memory[0x5e] << 8)
        final = {}
        _, clocks, _, writes, reads = run(program, names[ENTRY], mem, 0, 0, 0, 0,
            registers=regs, registers_out=final, preserved_registers=(), hardware_stack=True,
            io_read=bus.read, io_write=write, instruction_hook=hook, max_steps=6000 * n)
        assert final[24] == int(failed is None) and final[1] == 0
        assert len(starts) == len(ends) == draw_n
        assert len(work_begins) == len(work_ends) == draw_n
        assert all(b - a == 48 for a, b in zip(work_begins, work_ends))
        assert command_mask_ops == 24 * draw_n
        work_clocks.update(b - a for a, b in zip(work_begins, work_ends))
        overlapping_preparation_cycles += command_mask_ops * 2
        assert all(b - a == 1463 for a, b in zip(starts, ends))
        origin = sync[0][0]
        edges = [(origin + i * 1820, 0) for i in range(draw_n)]
        wanted_sync = [e for i, e in enumerate(edges) for e in (e, (origin + i * 1820 + 136, 1))]
        assert sync == wanted_sync, ('sync', sync[:8], wanted_sync[:8])
        assert [t for t, _ in video[::241]] == [origin + i * 1820 + 214 for i in range(draw_n)], ('video origin', [t - origin for t, _ in video[::241]])
        expected_video = []
        for i, row in enumerate(rows[:draw_n]):
            indices = []
            for j, value in enumerate(row):
                a, b = value & 15, value >> 4;indices.extend((a, b) if j % 2 == 0 else (b, a))
            expected_video += [(origin + i * 1820 + 214 + 6 * j, colors[v]) for j, v in enumerate(indices)]
            expected_video.append((origin + i * 1820 + 1649, 0))
        assert video == expected_video, ('pixels', label)
        expected_reads = [(spi + i * slot + j) & 131071 for i in range(draw_n) for j in range(gets[i])]
        assert bus.reads == expected_reads and bus.pending is None and bus.port & 16
        assert bytes(image) == before_image and mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        if failed is None:
            assert final[19] == 0 and final[8] | final[9] << 8 == (source if n % 2 == 0 else back)
        else:
            assert final[8] | final[9] << 8 == fronts[-1] and final[19] == n - failed
        # Only the first source row is seeded; all later front bytes must have
        # appeared as actual timed SPI stores before publication.
        assert fronts == [source if i % 2 == 0 else back for i in range(draw_n)]
        assert header_reads == 15 * draw_n
        assert literal_reads == sum(len(packets[i]) - 15 for i in range(draw_n))
        maximum = 4351 - min(sp);peak = max(peak, maximum)
        allowed = {0x22, 0x25, 0x28, 0x4e, 0x5d, 0x5e, 0xb3, names['sync_pulse'] & 65535} | audio_addrs
        allowed |= set(range(4352 - maximum, 4352)) | set(range(back, back + 76))
        if draw_n > 1:allowed |= set(range(source, source + 76))
        guarded = bytearray(before)
        for at in allowed:guarded[at] = mem[at]
        assert mem == guarded, ('unexpected memory write', label)
        assert mem[0xc00:0xc00 + n] == lengths and mem[pal:pal + 256] == palette(colors)
        assert all(mem[names[name] & 65535] == before[names[name] & 65535] for name in ('sound_enabled', 'mixer'))
        readable = audio_addrs | pcm_addrs | {0x4e, names['sync_pulse'] & 65535}
        readable |= set(range(source, source + 135)) | set(range(back, back + 135))
        readable |= set(range(pal, pal + 256)) | set(range(0xc00, 0xc00 + n))
        readable |= set(range(4352 - maximum, 4352))
        assert set(reads) <= readable, ('unexpected read', label, sorted(set(reads) - readable))
        assert final[14] | final[15] << 8 == 0xc00 + draw_n
        done = n if failed is None else failed
        assert final[12] | final[13] << 8 | final[18] << 16 == (spi + done * slot) & 131071
        reference = bytearray(before);expected_audio = [];expected_ref_sync = []
        def rw(at, value, clock):
            if at == 0x25:expected_ref_sync.append((clock, value & 1))
        def rh(pc, clock, r, memory):
            op, operands, _, _ = program[pc]
            if op == 'sts' and int(operands[0], 0) == 0xb3:expected_audio.append((clock + 2, r[int(operands[1][1:])]))
        run(program, names['stream_reference'], reference, 0, 0, 0, 0, registers={19: draw_n, 1: 0},
            hardware_stack=True, preserved_registers=(), io_write=rw, instruction_hook=rh, max_steps=6000 * n)
        ref_origin = expected_ref_sync[0][0]
        assert [(t - origin, v) for t, v in sync] == [(t - ref_origin, v) for t, v in expected_ref_sync]
        assert [(t - origin, v) for t, v in audio] == [(t - ref_origin, v) for t, v in expected_audio]
        assert all(mem[at] == reference[at] for at in audio_addrs)
        min_gap = min(min_gap, bus.minimum_read_gap);counts[label + '_' + str(slot)] += 1
        total_rows += draw_n;streamed_rows += max(0, draw_n - 1);underflows += failed is not None
        stats = by_slot[slot];stats['cases'] += 1;stats['rows'] += draw_n
        stats['streamed_rows'] += max(0, draw_n - 1);stats['underflows'] += failed is not None
        if slot == 64:overread_bytes += sum(max(0, g - slot) for g in gets[:draw_n])
        result_digest = digest if slot == 128 else compact_digest
        result_digest.update(bytes((draw_n, int(failed is None))));result_digest.update(bytes(v for _, v in video));result_digest.update(bytes(v for _, v in audio))

    def experiment(rows, colors, label, **kwargs):
        # Reuse exactly the same audio/register fixture and advance RNG only
        # once. The128-byte runs reproduce the frozen142 semantic vectors.
        before_rng = rng.getstate()
        run_one(rows, colors, label, slot=128, **kwargs)
        after_rng = rng.getstate()
        if all(len(packet(r)) <= 64 for r in rows[1:]):
            rng.setstate(before_rng)
            run_one(rows, colors, label, slot=64, **kwargs)
            rng.setstate(after_rng)

    experiment([bytes(120)] * 3, [216] + list(range(1, 16)), 'blank_smoke')
    baseline142_digest = None
    if not args.smoke:
        # No host replenishment or frame callback is allowed by experiment().
        for trial in range(128):
            rows = []
            for i in range(8):
                row = bytearray(120)
                for at in rng.sample(range(120), rng.randrange(12)):row[at] = rng.randrange(1, 256)
                rows.append(bytes(row))
            experiment(rows, list(rng.randbytes(16)), 'deterministic_sparse_streams', spi=(0x1ff80 + trial * 17) & 131071)
        for code in range(256):
            row = bytearray(120);row[code % 120] = code
            experiment([bytes(120), bytes(row)], list(rng.randbytes(16)), 'all256_incoming_pair_codes', spi=(0xff80 + code * 19) & 131071)
        old = json.loads(bind(ROOT / 'build/native-framebuffer-palette-v47/validation.json'))
        corpus = json.loads(bind(ROOT / 'build/native-pair-row-corpus-v140.json'));assert corpus['passed']
        supply = json.loads(bind(ROOT / 'build/native-mask-supply-v141.json'));assert supply['passed']
        for name, h in corpus['source_bindings'].items():bind(name, h)
        for profile in corpus['profiles']:
            match = profile['match'];raw = bind(ROOT / f'build/native-framebuffer-palette-v47/paired-rows-{match:02}.bin')
            colors = json.loads(bind(ROOT / f'build/native-palette-hash-v48/palette-{match:02}.json'))['colors']
            choices = [supply['profiles'][match]['worst'], profile['worst']]
            choices += [[rng.randrange(len(raw) // 448), i % 3] for i in range(222)]
            rows = [];ordered = None
            for index, phase in choices:
                row, ordered = semantic_row(raw[index * 448:(index + 1) * 448], colors, old['cases'][match]['blue'], phase)
                rows.append(row)
            assert len(rows) == 224 and len(packet(rows[1])) == profile['maximum_packet_bytes']
            assert receive_count(packet(rows[0])[:15]) == supply['profiles'][match]['minimum_received']
            for mode in (0, 1):
                rgb = [c[mode] for c in ordered] + [0] * (16 - len(ordered))
                experiment(rows, rgb, 'historical_full224row_sequences_normal_tired', spi=0x1ff80 if match & 1 else 0xffe7)
            field_profiles.append(dict(match=match, rows=224, modes=2, first_rows=choices[:2],
                                       all_three_alignments=True, first_acquisition=receive_count(packet(rows[0])[:15]),
                                       second_packet_bytes=len(packet(rows[1]))))
            print('PASS full-height row stream', match, args.compiler, flush=True)
        # Check maximum positive payload and explicit underflow at/above the
        # transport boundary, including a failure after a real publication.
        max_packet_row = bytes([17] * 61 + [0] * 59)
        experiment([bytes(120), max_packet_row], [216, 0] + list(range(2, 16)), 'exact76byte_next_packet')
        experiment([bytes(120), bytes([17] * 62 + [0] * 58)], [216, 0] + list(range(2, 16)), '77byte_packet_underflow_without_publication')
        adversarial = bytearray(120)
        for g in range(9):adversarial[g * 8:g * 8 + 4] = bytes([17]) * 4
        adversarial[72:74] = bytes([17]) * 2
        next53 = bytes([17] * 38 + [0] * 82)
        assert receive_count(packet(adversarial)[:15]) == 48
        experiment([bytes(adversarial), next53], [216, 0] + list(range(2, 16)), '48byte_acquisition_underflow_before_second_row')
        experiment([bytes(120), bytes(adversarial), next53], [216, 0] + list(range(2, 16)), 'underflow_after_one_successful_publication')
        experiment([bytes([17] * 120), bytes(120)], [216, 0] + list(range(2, 16)), 'dense_initial_row_underflow_without_truncation')
        for src, back, pal, spi in ((0x8f7, 0x9f0, 0x400, 0x1fff0), (0x7f1, 0x900, 0x600, 0xffe7)):
            experiment([bytes(120)] * 16, [216] + list(range(1, 16)), 'SRAM_page_and_17bit_SPI_wrap', source=src, back=back, pal=pal, spi=spi)
        experiment([bytes(120)] * 255, [216] + list(range(1, 16)), 'maximum255row_count')
        for slot in (64, 128):
            mem = bytearray(65536);mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');mem[0x22] = 0xb5
            before = bytes(mem);final = {}
            _, clocks, _, writes, reads = run(program, names[ENTRY], mem, 0, 0, 0, 0,
                registers={19: 0, 1: 0, 4: slot}, registers_out=final, preserved_registers=(), hardware_stack=True)
            assert final[24] == 1 and final[1] == 0 and not writes and not reads and bytes(mem) == before and clocks == 8
            counts['zero_rows_no_bus_or_memory_access_' + str(slot)] += 1;by_slot[slot]['cases'] += 1
        baseline142_digest = digest.hexdigest()
        assert baseline142_digest == 'b517f67f5d9537c5da24b856d7b6ec518f896b92c293dcd3afaf4dc6e7542fe2'
        experiment([bytes(120), bytes([17] * 49 + [0] * 71)], [216, 0] + list(range(2, 16)), 'exact64byte_next_packet')
        experiment([bytes(120), bytes([17] * 50 + [0] * 70)], [216, 0] + list(range(2, 16)), '65byte_packet_retained_in128byte_slots')
    for name in ('NativeMaskStreamFused.s', 'NativeMaskStreamFused.h'):bind(ROOT / 'src' / name)
    for name in (Path(__file__).name, 'pose_avr_test_cpu.py', 'test_native_packet_raster.py', 'avr_tools.py',
                 'generate_native_mask_raster_v141.py', 'native_pair_row_v140.py'):bind(ROOT / 'tools' / name)
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    value = dict(passed=True, component_only=True, smoke_only=args.smoke, compiler=args.compiler, seed=0x46914201,
                 cases=dict(counts), total_cases=sum(counts.values()), row_edge_cycles=1820,
                 rendered_rows=total_rows, later_rows_from_SPI_count=streamed_rows,
                 underflow_cases=underflows, historical_full_height_cases=field_profiles,
                 HSYNC_width=136, first_pixel_from_HSYNC=214, black_from_HSYNC=1649,
                 active_cycles=1463, peak_stack_bytes=peak, minimum_SPI_read_gap=min_gap,
                 later_rows_from_timed_SPI=True, underflow_checked_before_publication=True,
                 every_streamed_mask_and_literal_has_prior_SPI_store_of_same_row=True,
                 original_HSYNC_APU_executed_and_compared=True, static_SRAM_bytes=0,
                 fixture_audio_BSS_bytes=2, fixture_palette_disjoint_from_audio_BSS=True,
                 tested_SPI_slot_bytes=[64, 128], by_slot=by_slot, trusted_length_metadata=True,
                 contiguous_CPU_work_cycles=sorted(work_clocks), current_work_window_is_wait=True,
                 command_overlap_mask_preparation_cycles=overlapping_preparation_cycles,
                 compact_slot_cross_boundary_read_bytes=overread_bytes,
                 frozen142_vectors128_digest=baseline142_digest,
                 field224_plus_terminal_slots=225, compact_two_field_slot_bytes=28800,
                 original_two_field_slot_bytes=57600, slot_storage_bytes_saved=28800,
                 complete_game_memory_allocation_verified=False,
                 live_packet_producer_verified=False, complete_current_graphics_verified=False,
                 full_application_fit_verified=False, physical_video_verified=False,
                 field469_verified=False, whole_bout_pacing_verified=False, production_selected=False,
                 ship_eligible=False, goal_complete=False, new_release=False,
                 baseline128_result_sha256=digest.hexdigest(), compact64_result_sha256=compact_digest.hexdigest(), source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS mask stream', args.compiler, dict(counts), 'stack', peak, flush=True)


if __name__ == '__main__':main()
