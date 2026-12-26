#!/usr/bin/env python3
"""Bind exact fused active-loop code, timed SPI, original audio and scope."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from generate_native_pair_raster_v139 import source, schedule
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativePairRaster_Active'


def main():
    output = ROOT / 'build/native-pair-raster-verification-v139.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def report(path):
        v = json.loads(bind(path));assert v['passed'], path
        for name, h in v['source_bindings'].items():bind(name, h)
        return v

    previous = report(ROOT / 'build/native-packed-sprite-rows-verification-v138.json')
    assert bind(ROOT / 'src/NativePairRaster.s').decode() == source()
    assert schedule() == schedule()
    row_values = [];contract_values = []
    for cc, expected_joint in (('avr', 30688), ('gcc16', 31104)):
        folder = ROOT / f'build/native-pair-raster-{cc}-v139'
        v = report(folder / 'validation.json');c = report(folder / 'contract.json')
        row_values.append(v);contract_values.append(c)
        assert v['cases'] == {'all256_pair_codes_at_all120_positions': 256,
                              'palette_source_receive_SPI_address_boundaries': 4,
                              'historical_graphics_semantic_normal_tired': 448}
        assert v['compiler'] == c['compiler'] == cc and v['active_code_bytes'] == 214
        assert v['seed'] == 0x46913901 and v['result_sha256'] == 'beb8bfc7cacaeb16fa43e3b6f533dbfcba7f53e442badfea0b8f9456f12fd2b4'
        assert (v['pixels'], v['clocks_per_pixel'], v['first_OUT_instruction_cycle'],
                v['black_OUT_instruction_cycle'], v['first_pixel_active_cycle'], v['black_active_cycle'],
                v['active_call_cycles']) == (240, 6, 5, 1440, 6, 1441, 1448)
        assert (v['palette_bytes'], v['source_bytes'], v['receive_bytes']) == (512, 120, 61)
        assert v['minimum_SPI_read_gap'] == v['hardware_SPI_transfer_cycles'] == 16
        assert v['minimum_SPI_write_gap'] == 17
        assert (v['line_edge_interval'], v['HSYNC_pulse_width'], v['first_pixel_from_HSYNC'],
                v['wrapper_maximum_stack'], v['active_loop_internal_stack_bytes']) == (1820, 136, 214, 4, 0)
        for name in ('code_generated_exact', 'scheduling_search_reproducible', 'generic_runtime_pixels_no_shape_specialization',
                     'normal_tired_semantic_colors_preserved', 'incoming_byte0_primed_before_entry',
                     'exact61_SPI_reads_and_stores', 'no_pending_transfer',
                     'original_HSYNC_and_APU_instructions_executed', 'source_palette_input_guards_and_audio_state_verified',
                     'source_rows_from_host', 'actual_joint_active_bytes_exact',
                     'full120byte_stream_would_require_1920_SPI_cycles_per_line', 'compression_or_source_reuse_still_required'):
            assert v[name], name
        for name in ('next_row_expansion_or_producer_in_AVR', 'all_current_game_graphics_verified',
                     'new_original_ROM_execution', 'complete_physical_video_mode', 'full_application_fit_verified',
                     'field469_verified', 'whole_bout_pacing_verified', 'perfect_Mac_mechanics_verified',
                     'production_selected', 'ship_eligible', 'goal_complete', 'new_release'):
            assert not v[name], name
        assert c['positive_cases'] == 256 and c['invalid_priming_test_model_rejections'] == 1
        assert not c['invalid_priming_rejected_by_runtime_ASM'] and c['already_primed_SPI_state_supplied_by_test']
        for name in ('exact_custom_register_ABI_and_pointer_cursors', 'exact_source_palette_receive_and_IO_access_counts',
                     'r1_and_palette_high_page_and_stack_preserved', 'no_source_or_palette_mutations'):
            assert c[name], name
        assert c['active_internal_stack_bytes'] == 0 and c['active_cycles'] == 1448
        assert c['result_sha256'] == '7ae197acc9ee392d2143ec70d2e1a0a73db8c850d51b1a4b91d89a09cfcf5f41'
        raw = bind(folder / 'active.bin');standalone = elf_sections(bind(folder / 'active.elf'))
        assert len(raw) == 214 and standalone['.text'][1] == raw
        assert all(not standalone.get(name, (0, b''))[1] for name in ('.data', '.bss', '.noinit'))
        code, names = load(folder / 'active.elf')
        assert names[ENTRY] == 2 and not any(op in ('call', 'rcall', 'push', 'pop', 'lds', 'sts') for op, *_ in code.values())
        joint = folder / 'core-plus-active.elf';_, joint_names = load(joint);text = elf_sections(bind(joint))['.text']
        at = joint_names[ENTRY] - 2 - text[0];assert text[1][at:at + len(raw)] == raw
        sections = map_sections(folder / 'core-plus-active.map');assert sections == v['public_core_plus_active_sections']
        assert {s['name'] for s in sections} == {'.text', '.data'} and sum(s['bytes'] for s in sections) == expected_joint
        assert v['public_core_plus_active_flash'] == expected_joint < 61440
        for name in ('PO_Init', 'PO_StartMatch', 'PO_SetInput', 'PO_Frame', 'PO_Input_Poll', 'PO_MacSequence_Frame'):
            assert name in joint_names
        command = json.loads(bind(folder / 'joint-command.json'))
        assert '-mmcu=atmega644' in command and '-flto' in command and '-nostdlib' in command
        assert any('--relax,--gc-sections,-e,PO_Frame,' in arg for arg in command)
        assert not any(token in arg for arg in command for token in ('no-check-sections', 'allow-multiple-definition', '--defsym', '-Ttext', '--script'))
    assert bind(ROOT / 'build/native-pair-raster-avr-v139/active.bin') == bind(ROOT / 'build/native-pair-raster-gcc16-v139/active.bin')
    assert row_values[0]['historical_paired_row_cases'] == row_values[1]['historical_paired_row_cases']
    profiles = row_values[0]['historical_paired_row_cases'];assert len(profiles) == 14 and {p['match'] for p in profiles} == set(range(14))
    aliases = 0
    for p in profiles:
        assert len(p['row_indices']) == 16 and p['semantic_colors'] <= 16
        match = p['match'];raw = bind(ROOT / f'build/native-framebuffer-palette-v47/paired-rows-{match:02}.bin')
        for index in p['row_indices']:
            row = raw[index * 448:(index + 1) * 448];used = set(zip(row[:224], row[224:]))
            aliases += any(a != b and a[0] == b[0] and a[1] != b[1] for a in used for b in used)
    assert aliases == 7
    for path in (Path(__file__), ROOT / 'tools/generate_native_pair_raster_v139.py',
                 ROOT / 'tools/test_native_pair_raster_v139.py', ROOT / 'tools/test_native_pair_active_contract_v139.py',
                 ROOT / 'src/NativePairRaster.h', ROOT / 'src/NativePairRaster.s',
                 ROOT / 'docs/native_pair_raster_v139.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    value = dict(passed=True, component_only=True, active_code_bytes=214, checks_per_compiler=965, combined_checks=1930,
                 actual_six_cycle_pixels_and61_byte_SPI_and_original_HSYNC_APU=True,
                 custom_entry_ABI_and_access_counts_verified=True, semantic_alias_rows_preserved=aliases,
                 source_supply_from_host=True, live_compressed_next_row_supply_verified=False,
                 physical_raster_verified=False, full_application_fit_verified=False,
                 all_current_graphics_verified=False, field469_verified=False, whole_bout_pacing_verified=False,
                 perfect_full_Mac_mechanics_verified=False, production_selected=False,
                 full_goal_complete=False, goal_complete=False, ship_eligible=False, new_release=False,
                 release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS fused paired raster audit:', len(bindings), 'bindings;1930 checks; live source supply remains unverified', flush=True)


if __name__ == '__main__':main()
