#!/usr/bin/env python3
"""Execute generic paired-palette output with timed SPI and unchanged HSYNC/APU.

The current 120-byte source row is an owned SRAM fixture. Only 61 upcoming SPI
bytes are acquired. This is not a complete compressed producer or frame test.
"""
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
from generate_native_pair_raster_v139 import source, schedule, encode, lookup
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativePairRaster_Active'
NATIVE = ROOT / 'default/training-runtime'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();out = args.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == h, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    old = json.loads(bind(ROOT / 'build/native-packed-sprite-rows-verification-v138.json'));assert old['passed']
    for name, h in old['source_bindings'].items():bind(name, h)
    assembly = ROOT / 'src/NativePairRaster.s';assert bind(assembly).decode() == source()
    bind(ROOT / 'src/NativePairRaster.h')
    obj = out / 'active.o';elf = out / 'active.elf';binary = out / 'active.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c', str(assembly), '-o', str(obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--gc-sections,-e,' + ENTRY,
                    str(obj), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(obj);bind(elf);active_bytes = bind(binary)
    active_program, active_symbols = load(elf)

    # Keep the original kernel and mixer as a separate reference call. Fixed
    # symbol addresses come from the existing executable, for component SRAM
    # calibration only; they are not a link/fit claim for the full application.
    _, shipped = load(NATIVE / 'Playable.elf');bind(NATIVE / 'Playable.elf')
    sound = bind(ROOT / 'kernel/uzeboxSoundEngineCore.s').decode();start = sound.index('.macro WAIT ')
    wait = sound[start:sound.index('.endm', start) + len('.endm')]
    kernel = bind(ROOT / 'kernel/uzeboxVideoEngineCore.s').decode()
    hsync = kernel[kernel.index('hsync_pulse:'):kernel.index('.section .text.GetVsyncFlag')]
    folder = out / 'line';mode = folder / 'PlayableMode';mode.mkdir(parents=True, exist_ok=True)
    for name in ('videoMode.h', 'videoMode.def.h', 'mac_rows.inc', 'packed_pixels.inc'):
        path = mode / name;path.write_bytes(bind(NATIVE / 'PlayableMode' / name));bind(path)
    apu = folder / '2a03_inline.s';apu.write_bytes(bind(NATIVE / '2a03_inline.s'));bind(apu)
    flags = ['-mmcu=atmega644', '-DF_CPU=28636360UL', '-DVIDEO_MODE=0', '-DVIDEO_MODE_PATH=PlayableMode',
             '-DSOUND_MIXER=3', '-DAUDIO_OUT_HSYNC_CYCLES=175', '-DAUDIO_OUT_VSYNC_CYCLES=66',
             '-DINTRO_LOGO=0', '-DUART=0', '-I' + str(folder), '-I' + str(ROOT / 'kernel')]
    wrapper = '''
.section .text.pair_line,"ax",@progbits
.global pair_line
pair_line:
 ldi r18,255
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,pair_spi+2
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,pair_spi+1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,pair_spi
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r18
 call hsync_pulse
 lds r28,pair_source
 lds r29,pair_source+1
 lds r26,pair_receive
 lds r27,pair_receive+1
 lds r31,pair_palette
 ldi r17,10
 ldi r18,255
 clr r24
 call PO_NativePairRaster_Active
 sbi _SFR_IO_ADDR(PORTA),4
 WAIT r19,156
 call hsync_pulse
 clr r1
 ret
.section .text.sync_reference,"ax",@progbits
.global sync_reference
sync_reference:
 call hsync_pulse
 WAIT r19,800
 WAIT r19,823
 call hsync_pulse
 clr r1
 ret
'''
    line_source = folder / 'line.S'
    line_source.write_text('#include <avr/io.h>\n#include <defines.h>\n' + wait +
                          '\n#include "2a03_inline.s"\n.text\n' + hsync + wrapper)
    line_obj = folder / 'line.o';line_elf = folder / 'line.elf'
    subprocess.run([tool('avr-gcc'), *flags, '-c', str(line_source), '-o', str(line_obj)], check=True)
    params = dict(pair_source=0x800e20, pair_receive=0x800e22, pair_palette=0x800e24, pair_spi=0x800e25)
    addresses = dict(shipped, **params);defines = []
    undefined = subprocess.check_output([tool('avr-nm'), '-u', str(line_obj)], text=True)
    for line in undefined.splitlines():
        name = line.split()[-1]
        if name == ENTRY:continue
        assert name in addresses, name
        defines.append('-Wl,--defsym=' + name + '=' + hex(addresses[name]))
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--gc-sections,-e,pair_line,-u,sync_reference',
                    *defines, str(line_obj), str(obj), '-o', str(line_elf)], check=True)
    for path in (line_source, line_obj, line_elf):bind(path)
    program, symbols = load(line_elf)
    seed = 0x46913901;rng = random.Random(seed);counts = Counter();dig = hashlib.sha256()
    min_read = min_write = 999999;maximum_stack = 0;video_origin = None;active_cycles = None
    loop_branches = set();audio_samples = set()
    audio_addresses = {value & 65535 for name, value in symbols.items() if name.startswith('Apu')}
    audio_addresses.add((symbols['ApuNoiseLfsr'] + 1) & 65535)
    audio_addresses.update(symbols[name] & 65535 for name in ('po_pcm_read', 'po_pcm_div') if name in symbols)
    template = bytearray((i * 13 + 71) & 255 for i in range(65536))
    template[0x5d:0x5f] = (4351).to_bytes(2, 'little');template[0x22] = 0xb5;template[0x25] = 1

    def experiment(indices, colors, label, palette_page=1, src=0x900, rx=0xa00, base=0xffe7):
        nonlocal min_read, min_write, maximum_stack, video_origin, active_cycles
        assert len(colors) == 16 and 1 <= palette_page <= 12
        mem = bytearray(template)
        # Each run compares the same actual audio state to an isolated original
        # HSYNC/mixer call, including rare phase/noise/PCM counter branches.
        for name, at in symbols.items():
            if name.startswith('Apu'):mem[at & 65535] = rng.randrange(256)
        mem[(symbols['ApuNoiseLfsr'] + 1) & 65535] = 0
        mem[symbols['sync_pulse'] & 65535] = 250
        def put(name, value, n):
            at = symbols[name] & 65535;mem[at:at + n] = value.to_bytes(n, 'little')
        put('pair_source', src, 2);put('pair_receive', rx, 2);put('pair_palette', palette_page, 1);put('pair_spi', base, 3)
        raw = encode(indices);pal = lookup(colors)
        mem[src:src + 120] = raw;mem[256 * palette_page:256 * palette_page + 512] = pal
        incoming = rng.randbytes(61);image = bytearray(131072);image[base:base + 61] = incoming
        before = bytes(mem);bus = TimedSPI(image, mem);video = [];sync = [];audio = [];sp = [];starts = [];ends = []
        def write(at, value, clock):
            bus.write(at, value, clock)
            if at == 0x28:video.append((clock, value))
            if at == 0x25:sync.append((clock, value & 1))
        def instruction(pc, clock, registers, memory):
            op, operands, width, target = program[pc]
            if pc == symbols[ENTRY]:starts.append(clock)
            if op == 'ret' and symbols[ENTRY] <= pc < symbols[ENTRY] + len(active_bytes):ends.append(clock + 4)
            if op == 'sts' and int(operands[0], 0) == 0xb3:audio.append((clock + 2, registers[int(operands[1][1:])]))
            if op in ('breq', 'rjmp') and symbols[ENTRY] <= pc < symbols[ENTRY] + len(active_bytes):loop_branches.add(pc)
            sp.append(memory[0x5d] | memory[0x5e] << 8)
        final = {}
        _, cycles, _, writes, reads = run(program, symbols['pair_line'], mem, 0, 0, 0, 0,
            registers={r: 0 for r in range(32)}, registers_out=final, hardware_stack=True, preserved_registers=(),
            io_read=bus.read, io_write=write, instruction_hook=instruction, max_steps=6000)
        assert len(starts) == 10 and len(ends) == 1 and ends[0] - starts[0] == 1448
        assert starts == [starts[0] + 144 * i for i in range(10)]
        origin = sync[0][0];current_origin = video[0][0] - origin
        if video_origin is None:video_origin = current_origin
        assert video_origin == current_origin
        expected_video = [(starts[0] + 6 + 6 * i, colors[index]) for i, index in enumerate(indices)] + [(starts[0] + 1441, 0)]
        assert video == expected_video, next(((i, a, b) for i, (a, b) in enumerate(zip(video, expected_video)) if a != b), ('length', len(video)))
        assert sync == [(origin, 0), (origin + 136, 1), (origin + 1820, 0), (origin + 1956, 1)], sync
        assert len(audio) == 2 and audio[1][0] - audio[0][0] == 1820
        assert bus.reads == list(range(base, base + 61)) and mem[rx:rx + 61] == incoming
        assert bus.pending is None and bus.port & 16
        assert bytes(image[base:base + 61]) == incoming
        assert final[1] == 0 and mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        assert mem[src:src + 120] == raw and mem[palette_page * 256:palette_page * 256 + 512] == pal
        max_stack = 4351 - min(sp);maximum_stack = max(maximum_stack, max_stack)
        allowed = {0x22, 0x25, 0x28, 0x4e, 0x5d, 0x5e, 0xb3, symbols['sync_pulse'] & 65535}
        allowed.update(audio_addresses);allowed.update(range(4352 - max_stack, 4352));allowed.update(range(rx, rx + 61))
        guarded = bytearray(before)
        for at in allowed:guarded[at] = mem[at]
        assert mem == guarded, 'Unexpected memory write'
        # Original HSYNC/APU binary, separate entry, exact timestamps/state.
        reference = bytearray(before);expected_audio = [];expected_sync = []
        def reference_write(at, value, clock):
            if at == 0x25:expected_sync.append((clock, value & 1))
        def reference_instruction(pc, clock, registers, memory):
            op, operands, _, _ = program[pc]
            if op == 'sts' and int(operands[0], 0) == 0xb3:expected_audio.append((clock + 2, registers[int(operands[1][1:])]))
        run(program, symbols['sync_reference'], reference, 0, 0, 0, 0,
            registers={r: 0 for r in range(32)}, hardware_stack=True, preserved_registers=(),
            io_write=reference_write, instruction_hook=reference_instruction, max_steps=4000)
        first = expected_sync[0][0]
        assert [(t - origin, v) for t, v in sync] == [(t - first, v) for t, v in expected_sync]
        assert [(t - origin, v) for t, v in audio] == [(t - first, v) for t, v in expected_audio]
        assert all(mem[at] == reference[at] for at in audio_addresses)
        min_read = min(min_read, bus.minimum_read_gap);min_write = min(min_write, bus.minimum_write_gap)
        active_cycles = ends[0] - starts[0];counts[label] += 1;audio_samples.update(v for _, v in audio)
        dig.update(bytes(indices));dig.update(bytes(colors));dig.update(bytes(v for _, v in video));dig.update(incoming)

    for i in range(256):
        # Every byte code appears at every pair position across the256 cases.
        indices = [v for p in range(120) for v in (((p + i) & 15), ((p + i) >> 4 & 15))]
        experiment(indices, [(i * 19 + c * 37) & 255 for c in range(16)], 'all256_pair_codes_at_all120_positions')
    for i, (page, src, rx, base) in enumerate(((1, 0x8f3, 0xaed, 0), (3, 0x9f1, 0xbef, 0xffe7),
                                              (6, 0x9f7, 0xbfe, 0x1ffa0), (9, 0x5f1, 0x7ef, 0x10000))):
        experiment([rng.randrange(16) for _ in range(240)], list(rng.randbytes(16)),
                   'palette_source_receive_SPI_address_boundaries', page, src, rx, base)
    # Existing semantic normal/tired rows preserve identical normal RGB values
    # with distinct tired behavior; no palette quantization or merging.
    historical = ROOT / 'build/native-framebuffer-palette-v47'
    old_rows = json.loads(bind(historical / 'validation.json'));assert old_rows['passed']
    profile_cases = []
    for match in range(14):
        path = historical / f'paired-rows-{match:02}.bin';raw = bind(path, old_rows['source_bindings'][str(path.resolve())])
        meta = json.loads(bind(ROOT / f'build/native-palette-hash-v48/palette-{match:02}.json'))
        colors = [tuple(c) for c in meta['colors']];assert len(colors) <= 16;ids = {value: i for i, value in enumerate(colors)}
        blue = old_rows['cases'][match]['blue'];blue_id = ids[blue, blue]
        total = len(raw) // 448;assert len(raw) == total * 448
        chosen = sorted({i * (total - 1) // 15 for i in range(16)})
        for index in chosen:
            normal, tired = raw[index * 448:index * 448 + 224], raw[index * 448 + 224:(index + 1) * 448]
            indices = [blue_id] * 8 + [ids[pair] for pair in zip(normal, tired)] + [blue_id] * 8
            for mode in (0, 1):
                rgb = [c[mode] for c in colors] + [0] * (16 - len(colors))
                experiment(indices, rgb, 'historical_graphics_semantic_normal_tired')
        profile_cases.append(dict(match=match, semantic_colors=len(colors), row_indices=chosen))
        print('PASS paired mutable palette raster', match, args.compiler, flush=True)
    # Actual public gameplay objects plus pure active loop, not a full renderer.
    previous = ROOT / f'build/native-public-core-graphics-{args.compiler}-v137'
    command = json.loads(bind(previous / 'public-core-command.json'))
    command = [a.replace(str(previous / 'public-core.map'), str(out / 'core-plus-active.map'))
                .replace(str(previous / 'public-core.elf'), str(out / 'core-plus-active.elf')) for a in command]
    command[command.index('-lc'):command.index('-lc')] = ['-Wl,-u,' + ENTRY, str(obj)]
    subprocess.run(command, check=True)
    (out / 'joint-command.json').write_text(json.dumps(command, indent=2) + '\n');bind(out / 'joint-command.json')
    joint = out / 'core-plus-active.elf';bind(joint);bind(out / 'core-plus-active.map')
    joint_sections = map_sections(out / 'core-plus-active.map');joint_flash = sum(s['bytes'] for s in joint_sections)
    _, names = load(joint);standalone = elf_sections(bind(elf))['.text'];actual = elf_sections(bind(joint))['.text']
    lead = active_symbols[ENTRY] - standalone[0];at = names[ENTRY] - lead - actual[0]
    assert actual[1][at:at + len(active_bytes)] == active_bytes
    assert joint_flash <= 61440 and {s['name'] for s in joint_sections} == {'.text', '.data'}
    for name in ('generate_native_pair_raster_v139.py', 'test_native_pair_raster_v139.py',
                 'test_native_packet_raster.py', 'pose_avr_test_cpu.py', 'avr_tools.py'):
        bind(ROOT / 'tools' / name)
    for path, h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    value = dict(passed=True, component_only=True, compiler=args.compiler, cases=dict(counts), seed=seed,
                 active_code_bytes=len(active_bytes), code_generated_exact=True, scheduling_search_reproducible=True,
                 generic_runtime_pixels_no_shape_specialization=True, pixels=240, clocks_per_pixel=6,
                 first_OUT_instruction_cycle=5, black_OUT_instruction_cycle=1440,
                 first_pixel_active_cycle=6, black_active_cycle=1441, active_call_cycles=active_cycles,
                 normal_tired_semantic_colors_preserved=True, palette_bytes=512, source_bytes=120, receive_bytes=61,
                 minimum_SPI_read_gap=min_read, minimum_SPI_write_gap=min_write, hardware_SPI_transfer_cycles=16,
                 incoming_byte0_primed_before_entry=True, exact61_SPI_reads_and_stores=True, no_pending_transfer=True,
                 original_HSYNC_and_APU_instructions_executed=True, line_edge_interval=1820,
                 HSYNC_pulse_width=136, source_palette_input_guards_and_audio_state_verified=True,
                 first_pixel_from_HSYNC=video_origin, wrapper_maximum_stack=maximum_stack,
                 active_loop_internal_stack_bytes=0, audio_sample_values_observed=len(audio_samples),
                 source_rows_from_host=True, next_row_expansion_or_producer_in_AVR=False,
                 historical_paired_row_cases=profile_cases, all_current_game_graphics_verified=False,
                 new_original_ROM_execution=False, complete_physical_video_mode=False,
                 full_application_fit_verified=False, public_core_plus_active_flash=joint_flash,
                 public_core_plus_active_sections=joint_sections, actual_joint_active_bytes_exact=True,
                 full120byte_stream_would_require_1920_SPI_cycles_per_line=True,
                 compression_or_source_reuse_still_required=True, field469_verified=False,
                 whole_bout_pacing_verified=False, perfect_Mac_mechanics_verified=False,
                 production_selected=False, ship_eligible=False, goal_complete=False, new_release=False,
                 release_sha256=old['release_sha256'], result_sha256=dig.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('PASS fused paired active raster', args.compiler, sum(counts.values()), 'cases;', len(active_bytes),
          'code bytes;', active_cycles, 'cycles;', min_read, 'minimum SPI gap;', joint_flash, 'core+active bytes', flush=True)


if __name__ == '__main__':main()
