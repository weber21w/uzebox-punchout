#!/usr/bin/env python3
"""Execute packed glyph -> host packet -> relocated raster for every stencil.

The packet serialization and synthetic blue background remain host fixtures.
This verifies component integration, not a live packet producer or game frame.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import tool
from build_native_row_memo_packed import map_sections
from generate_native_mask_raster_v141 import literals, palette, receive_count
from native_tagged_glyphs_v144 import colors, color
from pose_avr_test_cpu import load, run
from test_native_mask_raster_v141 import header
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
CASE = 'PO_NativePackedGlyph_DrawCase'
PALETTE = 'PO_NativeTaggedGlyph_BuildPalette'
ACTIVE = 'PO_NativeMaskRaster_Active'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args()
    out = ROOT / f'build/native-packed-glyph-raster-{args.compiler}-v145'
    out.mkdir(exist_ok=True)
    output = out / 'validation.json'; output.write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve(); raw = path.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
        assert expected is None or sha == expected, path
        assert bindings.get(str(path), sha) == sha, path
        bindings[str(path)] = sha
        return raw

    parent = ROOT / f'build/native-packed-glyph-decoder-{args.compiler}-v145'
    proof = json.loads(bind(parent / 'validation.json')); assert proof['passed']
    for path, sha in proof['source_bindings'].items(): bind(path, sha)
    command = json.loads(bind(parent / 'core-plus-glyph-raster-command.json'))
    elf = out / 'joint.elf'; mapfile = out / 'joint.map'; binary = out / 'joint.bin'
    command = [value.replace(str(parent / 'core-plus-glyph-raster.map'), str(mapfile)) for value in command]
    command[-1] = str(elf)
    harness = ROOT / f'build/native-mask-raster-{args.compiler}-v141/harness.o'
    bind(harness); bind(harness.with_suffix('.s'))
    command[-2:-2] = [str(harness), '-Wl,-u,mask_harness,-e,mask_harness']
    command_file = out / 'command.json'; command_file.write_text(json.dumps(command, indent=2) + '\n'); bind(command_file)
    result = subprocess.run(command, capture_output=True, text=True)
    log = out / 'link.log'; log.write_text(result.stdout + result.stderr); bind(log)
    assert result.returncode == 0, result.stderr
    bind(mapfile); bind(elf)
    sections = map_sections(mapfile)
    allocated = sum(s['bytes'] for s in sections)
    flash_end = max(s['load_address'] + s['bytes'] for s in sections)
    assert allocated <= 61440 and flash_end <= 61440
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    flash = bind(binary).ljust(65536, b'\0')
    program, names = load(elf)
    for name in ('PO_Init', 'PO_StartMatch', 'PO_SetInput', 'PO_Frame', 'PO_RamRead8', 'PO_RamWrite8', 'PO_TableReset', 'PO_TableByte',
                 CASE, PALETTE, ACTIVE, 'PO_NativeTaggedGlyph_Draw', 'PO_NativePackedGlyph_Cases', 'PO_NativeTaggedCatalog_Data', 'PO_NativeTaggedCatalog_Roles'):
        assert name in names, name
    manifest = json.loads(bind(ROOT / f'build/native-packed-glyph-cases-{args.compiler}-v145/catalog.json'))
    seed = 0x46914503; rng = random.Random(seed)
    base_mem = bytearray((i * 37 + 19) & 255 for i in range(65536)); base_mem[0x5f] &= 127
    base_mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
    role_colors = []
    for mode in range(2):
        lut, fixed = colors(mode, rng)
        mem = bytearray(base_mem); mem[0x100:0x200] = lut
        mem[0x600:0x605] = bytes(fixed[r] for r in range(16, 21))
        result, _, _, _, _ = run(program, names[PALETTE], mem, 0, 0, 0, 0, hardware_stack=True,
            flash=flash, registers={24: 0, 25: 5, 22: 0, 23: 1, 20: 0, 21: 6})
        assert result == 1
        expected = [color((role['kind'], role['value']), lut, fixed) for role in manifest['roles']]
        assert mem[0x501:0x50d] == bytes(expected)
        role_colors.append([64] + list(mem[0x501:0x50d]) + [0, 0, 0])
    digest = hashlib.sha256(); counts = Counter(); rx_hist = Counter(); packet_hist = Counter()
    max_stack = 0; min_gap = 999999; draw_hist = Counter()
    for case_id, case in enumerate(manifest['cases']):
        # The actual packed case leaf writes semantic IDs into a blue row.
        mem = bytearray(base_mem); mem[0x900:0x9f0] = bytes(240)
        mem[0x400:0x40d] = bytes(range(13))
        final = {}
        result, clocks, _, writes, reads = run(program, names[CASE], mem, 0, 0, 0, 0, hardware_stack=True,
            flash=flash, registers_out=final,
            registers={24: 8, 25: 9, 22: case_id & 255, 23: case_id >> 8, 20: 255, 18: 0, 19: 4})
        assert result == 1 and final[1] == 0
        semantic = bytearray(240)
        wanted = set()
        for x, role in case['points']:
            index = 8 + case['anchor'] + x
            semantic[index] = role; wanted.add(0x900 + index)
        assert mem[0x900:0x9f0] == semantic
        assert set(writes) - set(range(0x10f8, 0x1100)) == wanted
        assert set(reads) <= set(range(0x400, 0x40d)) | set(range(0x10f8, 0x1100))
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        draw_hist[clocks] += 1; counts['actual_semantic_stencils'] += 1
        # v141's alternating pair order is part of the raster transport.
        row = bytes((semantic[2 * i] | semantic[2 * i + 1] << 4) if i % 2 == 0
                    else (semantic[2 * i + 1] | semantic[2 * i] << 4) for i in range(120))
        masks = header(row); data = literals(row); nrx = receive_count(masks)
        packet_hist[15 + len(data)] += 1
        for mode, dac in enumerate(role_colors):
            src = 0x700; rx = 0xb00; pal = 0x500; spi = (0x1ffe7 + case_id * 67) & 131071
            memory = bytearray(base_mem); memory[0x22] &= ~16
            memory[src:src + 15 + len(data)] = masks + data
            memory[pal:pal + 256] = palette(dac)
            payload = rng.randbytes(76); image = bytearray(131072)
            for i, value in enumerate(payload): image[(spi + i) & 131071] = value
            before = bytes(memory); bus = TimedSPI(image, memory)
            bus.phase = 4; bus.address = (spi + 1) & 131071; bus.reads = [spi]
            bus.incoming = payload[0]; bus.last_write = -17
            regs = {r: rng.randrange(256) for r in range(32)}
            regs.update({1: 0, 2: dac[0], 3: 0, 4: 255, 6: 64, 7: 4, 16: 15,
                24: rx & 255, 25: rx >> 8, 26: (src + 15) & 255, 27: (src + 15) >> 8,
                29: pal >> 8, 30: (src + 15) & 255, 31: (src + 15) >> 8})
            videos = []; start = []; end = []; sps = []

            def write(at, value, clock):
                bus.write(at, value, clock)
                if at == 0x28: videos.append((clock, value))

            def instruction(pc, clock, registers, ram):
                if pc == names[ACTIVE]: start.append(clock)
                if pc == names['PO_NativeMaskRaster_Return']: end.append(clock + 4)
                sps.append(ram[0x5d] | ram[0x5e] << 8)

            final = {}
            _, _, _, writes, reads = run(program, names['mask_harness'], memory, 0, 0, 0, 0,
                registers=regs, registers_out=final, preserved_registers=(), hardware_stack=True,
                io_read=bus.read, io_write=write, instruction_hook=instruction, max_steps=5000)
            assert len(start) == len(end) == 1 and end[0] - start[0] == 1463
            expected = [(start[0] + 18 + 6 * i, dac[role]) for i, role in enumerate(semantic)]
            expected.append((start[0] + 1453, 0))
            assert videos == expected, ('pixels/cadence', case_id, mode)
            assert bus.pending is None and not bus.port & 16
            assert bus.reads == [(spi + i) & 131071 for i in range(nrx)]
            assert memory[rx:rx + nrx] == payload[:nrx]
            assert final[24] | final[25] << 8 == rx + nrx
            assert final[26] | final[27] << 8 == src + 15 + len(data)
            assert final[29] == pal >> 8 and final[16] == 0 and final[1] == 0
            assert all(final[r] == regs[r] for r in (*range(2, 5), *range(6, 16), 18, 19))
            assert memory[0x5d:0x5f] == (4351).to_bytes(2, 'little')
            peak = 4351 - min(sps); assert peak in (15, 17)
            stack = set(range(4352 - peak, 4352))
            want_reads = Counter(range(src, src + 15 + len(data))) + Counter(stack) + Counter({0x4e: nrx})
            for value in data:
                want_reads[pal + value] += 1
                want_reads[pal + ((value >> 4 | value << 4) & 255)] += 1
            assert Counter(reads) == want_reads
            assert Counter(writes) == Counter(stack) + Counter(range(rx, rx + nrx)) + Counter({0x28: 241, 0x4e: nrx - 1})
            guarded = bytearray(before)
            for at in stack | set(range(rx, rx + nrx)) | {0x28, 0x4e}: guarded[at] = memory[at]
            assert memory == guarded
            max_stack = max(max_stack, peak); min_gap = min(min_gap, bus.minimum_read_gap)
            rx_hist[nrx] += 1; counts['normal' if mode == 0 else 'tired'] += 1
            digest.update(case_id.to_bytes(2, 'little') + bytes((mode,)))
            digest.update(bytes(value for _, value in videos)); digest.update(payload[:nrx])
        if case_id % 256 == 255: print('PASS relocated stencil raster', case_id + 1, args.compiler, flush=True)
    assert counts == dict(actual_semantic_stencils=3671, normal=3671, tired=3671)
    for name in (Path(__file__).name, 'test_native_mask_raster_v141.py', 'test_native_packet_raster.py',
                 'generate_native_mask_raster_v141.py', 'native_tagged_glyphs_v144.py', 'pose_avr_test_cpu.py'):
        bind(ROOT / 'tools' / name)
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    value = dict(passed=True, component_only=True, compiler=args.compiler, seed=seed,
        cases=dict(counts), allocated_flash_bytes=allocated, flash_load_end=flash_end,
        strict61440_joint_with_harness=True, public_core_and_all_catalog_APIs_retained=True,
        normal_tired_stencil_pixels_and_opaque_zero_preserved=True, relocated_raster_executed=True,
        active_cycles=1463, pixel_cycles=6, first_pixel_from_active=18, black_from_active=1453,
        modeled_minimum_SPI_read_gap=min_gap, peak_raster_stack_bytes=max_stack,
        draw_cycle_histogram=dict(sorted(draw_hist.items())), received_byte_histogram=dict(sorted(rx_hist.items())),
        packet_byte_histogram=dict(sorted(packet_hist.items())), result_sha256=digest.hexdigest(),
        host_packet_serialization=True, synthetic_blue_background=True, game_OAM_selection=False,
        live_AVR_packet_producer_verified=False, full_frame_graphics_verified=False,
        full_application_fit_verified=False, physical_video_verified=False, field469_verified=False,
        whole_bout_pacing_verified=False, production_selected=False, ship_eligible=False,
        goal_complete=False, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS packed glyph raster', args.compiler, dict(counts), allocated, 'flash bytes', flush=True)


if __name__ == '__main__': main()
