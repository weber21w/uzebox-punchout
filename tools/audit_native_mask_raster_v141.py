#!/usr/bin/env python3
"""Bind direct compressed output, acquisition limits and remaining scope."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from generate_native_mask_raster_v141 import source, schedule, palette, literals, receive_count
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativeMaskRaster_Active'


def main():
    output = ROOT / 'build/native-mask-raster-verification-v141.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def report(path):
        v = json.loads(bind(path));assert v['passed'], path
        for name, h in v['source_bindings'].items():
            if name in bindings:assert bindings[name] == h, name
            else:bind(name, h)
        return v

    previous = report(ROOT / 'build/native-pair-row-verification-v140.json')
    supply = report(ROOT / 'build/native-mask-supply-v141.json')
    assert supply['historical_phase_rows'] == 197130 and supply['minimum_received'] == 53 and supply['maximum_received'] == 76
    assert supply['rows_below_maximum_next_packet'] == 0 and supply['maximum_historical_packet'] == 53
    assert supply['result_sha256'] == 'fc048b954d280c1fd38ddf4adfd2d5df98fb3f56f4281bfd9b5d0c39c3b8d7c5'
    assert len(supply['profiles']) == 14
    assert all(p['minimum_received'] == (53 if p['match'] == 1 else 55) for p in supply['profiles'])
    assert bind(ROOT / 'src/NativeMaskRaster.s').decode() == source()
    expected_cases = {'all256_pair_codes_at_all120_positions': 256,
                      'all256_bitmap_values_at_all15_positions': 3840,
                      'all_literal_counts_including_dense_rows': 121,
                      'SRAM_palette_SPI_boundaries': 3,
                      'historical_normal_tired_all_profiles_phases': 1372,
                      'historical_minimum_acquisition_rows_normal_tired': 28,
                      'actual_joint_relocated_handlers': 256}
    values = [];counterexamples = []
    for cc in ('avr', 'gcc16'):
        folder = ROOT / f'build/native-mask-raster-{cc}-v141';v = report(folder / 'validation.json');values.append(v)
        assert v['compiler'] == cc and v['seed'] == 0x46914101
        assert v['cases'] == expected_cases and v['total_cases'] == 5876
        assert (v['active_call_cycles'], v['first_pixel_callback'], v['black_callback']) == (1463, 18, 1453)
        assert (v['palette_bytes'], v['maximum_receive_bytes'], v['stack_masks'], v['wrapper_peak_stack']) == (256, 76, 15, 17)
        assert v['minimum_SPI_read_gap'] == 16
        assert min(map(int, v['receive_count_histogram'])) == 2 and max(map(int, v['receive_count_histogram'])) == 76
        for key in ('actual_custom_ABI_and_exact_memory_IO_counts', 'uniform6_cycle_pixel_spacing',
                    'pure_ASM_no_full120byte_row_expansion', 'both_normal_tired_semantics_preserved',
                    'actual_joint_relocated_templates_executed', 'source_from_host'):
            assert v[key], key
        for key in ('live_next_row_supply_verified', 'full_application_fit_verified', 'physical_video_verified',
                    'field469_verified', 'whole_bout_pacing_verified', 'production_selected', 'ship_eligible', 'goal_complete'):
            assert not v[key], key
        obj_sections = elf_sections(bind(folder / 'active.o'))
        assert len(obj_sections['.text.PO_NativeMaskRaster'][1]) == 6144
        assert len(obj_sections['.text.PO_NativeMaskRaster_Control'][1]) == 32
        raw = bind(folder / 'active.bin');assert len(raw) == v['standalone_text_bytes'] == 6244
        assert elf_sections(bind(folder / 'active.elf'))['.text'][1] == raw
        assert hashlib.sha256(raw).hexdigest() == '21da87cb53ff4c915a354fa7572f6192978bee46b31ca71e15e8b969a08f2a0a'
        actual = map_sections(folder / 'core-plus-mask.map');assert actual == v['joint_sections']
        assert sum(s['bytes'] for s in actual) == v['public_core_plus_mask_flash'] < 61440
        _, joint_names = load(folder / 'core-plus-mask.elf')
        for key in ('PO_Init', 'PO_StartMatch', 'PO_Frame', 'PO_SetInput', 'PO_Input_Poll', 'PO_MacSequence_Frame', ENTRY):
            assert key in joint_names
        command = json.loads(bind(folder / 'joint-command.json'))
        assert '-mmcu=atmega644' in command and '-flto' in command and '-nostdlib' in command
        assert any('--relax,--gc-sections,-e,PO_Frame,' in arg for arg in command)
        assert not any(token in arg for arg in command for token in ('no-check-sections', 'allow-multiple-definition', '--defsym', '-Ttext', '--script'))
        # A real executed counterexample to using only literal count as a
        # universal acquisition guarantee. Its shape is deliberately dispersed.
        row = bytearray(120)
        for g in range(9):row[g * 8:g * 8 + 4] = bytes([17]) * 4
        row[72:74] = bytes([17]) * 2
        masks = bytes(sum(bool(row[g * 8 + b]) << b for b in range(8)) for g in range(15))
        assert sum(b.bit_count() for b in masks) == 38 and receive_count(masks) == 48
        colors = [216, 0] + list(range(2, 16));mem = bytearray(65536)
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');mem[0x900:0x935] = masks + literals(row)
        mem[0x100:0x200] = palette(colors);image = bytearray(i & 255 for i in range(131072));bus = TimedSPI(image, mem)
        bus.phase = 4;bus.address = 1;bus.reads = [0];bus.incoming = 0;bus.last_write = -17
        video = [];starts = [];ends = []
        def write(at, value, clock):
            bus.write(at, value, clock)
            if at == 0x28:video.append((clock, value))
        program, names = load(folder / 'active.elf')
        def hook(pc, clock, r, memory):
            if pc == names[ENTRY]:starts.append(clock)
            if pc == names['PO_NativeMaskRaster_Return']:ends.append(clock + 4)
        final = {}
        run(program, names['mask_harness'], mem, 0, 0, 0, 0, hardware_stack=True, preserved_registers=(),
            registers={1: 0, 2: 216, 3: 0, 4: 255, 6: 64, 7: 4, 16: 15,
                       24: 0, 25: 11, 26: 15, 27: 9, 29: 1, 30: 15, 31: 9},
            registers_out=final, io_read=bus.read, io_write=write, instruction_hook=hook, max_steps=5000)
        assert len(starts) == len(ends) == 1 and ends[0] - starts[0] == 1463
        pixels = [0 if row[p // 2] else 216 for p in range(240)]
        assert video == [(starts[0] + 18 + p * 6, rgb) for p, rgb in enumerate(pixels)] + [(starts[0] + 1453, 0)]
        assert bus.reads == list(range(48)) and mem[0xb00:0xb30] == bytes(range(48)) and bus.pending is None
        assert final[1] == 0 and mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        counterexamples.append(dict(compiler=cc, literals=38, receives=48, exact_full240pixels=True))
    assert values[0]['result_sha256'] == values[1]['result_sha256']
    assert bind(ROOT / 'build/native-mask-raster-avr-v141/active.bin') == bind(ROOT / 'build/native-mask-raster-gcc16-v141/active.bin')
    for family in ('low', 'high', 'final'):
        for mask in range(16):
            plan, slots = schedule(family, mask)
            assert plan[-1][0] == 45 and len(slots) <= (3 if family == 'low' else 2)
    for path in (Path(__file__), ROOT / 'src/NativeMaskRaster.h', ROOT / 'src/NativeMaskRaster.s',
                 ROOT / 'tools/generate_native_mask_raster_v141.py', ROOT / 'tools/test_native_mask_raster_v141.py',
                 ROOT / 'tools/probe_native_mask_supply_v141.py', ROOT / 'docs/native_mask_raster_v141.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    result = dict(passed=True, component_only=True, checks_per_compiler=5876, combined_linked_checks=11752,
                  additional_executed_sparse_counterexamples=counterexamples, historical_phase_cases=197130,
                  minimum_historical_acquisition=53, maximum_historical_packet=53, maximum_acquisition=76,
                  universal53byte_guarantee_from38literal_bound=False, direct_compressed_output=True,
                  no_full120byte_row_reconstruction=True, palette_bytes=256, component_code_bytes=6176,
                  current_row_source_from_host=True, continuous_FIFO_or_capped_read_protocol=False,
                  new_HSYNC_APU_integration=False, live_next_row_supply_verified=False,
                  complete_current_graphics_verified=False, full_application_fit_verified=False,
                  new_ROM_execution=False, physical_video_verified=False, field469_verified=False,
                  whole_bout_pacing_verified=False, perfect_full_Mac_mechanics_verified=False,
                  production_selected=False, ship_eligible=False, new_release=False,
                  goal_complete=False, full_goal_complete=False, release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS direct mask audit:', len(bindings), 'bindings;11752 checks +2 executed supply counterexamples', flush=True)


if __name__ == '__main__':main()
