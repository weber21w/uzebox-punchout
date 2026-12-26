#!/usr/bin/env python3
"""Bind all64 event selection, cached output, captured-ROM lineage and real fit."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-oam-schedule-verification-v146.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve(); raw = path.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
        assert expected is None or sha == expected, path
        assert bindings.get(str(path), sha) == sha, path
        bindings[str(path)] = sha
        return raw

    def report(path):
        value = json.loads(bind(path)); assert value['passed'], path
        for name, sha in value['source_bindings'].items():
            if name in bindings: assert bindings[name] == sha, name
            else: bind(name, sha)
        return value

    previous = report(ROOT / 'build/native-packed-glyph-cases-verification-v145.json')
    values = []
    expected_cases = dict(builds=2289, valid_lines=69626, cached_lines=52766, event_lines=16860,
        all_Y_boundary_fields=512, all_index_boundary_fields=1536, flat_baseline_lines=21208,
        repeated_rows=1920, rewind_guards=240, fields=240, adversarial_fields=32, random_fields=128,
        committed_ROM_fields=40, build_argument_guards=256, line_argument_guards=16,
        invalid_header_guards=9, compiled_public_C_caller=1, relocated_committed_ROM_fields=40)
    for cc in ('avr', 'gcc16'):
        folder = ROOT / f'build/native-oam-schedule-{cc}-v146'
        value = report(folder / 'validation.json'); values.append(value)
        assert value['compiler'] == cc and value['seed'] == 0x46914601
        assert value['cases'] == expected_cases
        assert (value['state_bytes'], value['static_SRAM_bytes'], value['code_bytes']) == (152, 0, 546)
        assert (value['build_stack_bytes'], value['line_stack_bytes'], value['peak_observed_stack_bytes']) == (2, 2, 4)
        assert (value['build_max_cycles'], value['line_min_cycles'], value['line_max_cycles']) == (32312, 60, 3005)
        assert sum(value['build_cycle_histogram'].values()) == 2289
        assert sum(value['line_cycle_histogram'].values()) == 69626
        assert value['result_sha256'] == 'ff1b3311129c10cfed28f9a70b8f9290d2e409ef4d8d833381c4e878b6ea6c70'
        for key in ('exact_all64_first8_and_nonwrapping_Y', 'exact_height8_and16',
                    'active_set_and_cursors_verified', 'whole_memory_read_write_guards',
                    'immutable_OAM', 'C_ABI_and_public_C_caller_verified',
                    'arbitrary_monotonic_jumps_and_repeats_verified', 'strict61440_joint_link_passed'):
            assert value[key], key
        old = report(ROOT / f'build/native-packed-sprite-rows-{cc}-v138/validation.json')
        assert value['committed_fixtures'] == [dict(match=f['match'], index=f['snapshot'], height=f['height'])
                                              for f in old['committed_ROM_snapshot_fixtures']]
        assert len(value['committed_fixtures']) == 40 and {f['match'] for f in value['committed_fixtures']} == set(range(14))
        real = [t for t in value['timings'] if t['kind'] == 'committed_ROM_fields']
        assert len(real) == 40
        assert (min(t['build_cycles'] for t in real), max(t['build_cycles'] for t in real)) == (1898, 2643)
        assert (min(t['build_plus241_lines'] for t in real), max(t['build_plus241_lines'] for t in real)) == (23080, 27224)
        assert all(t['flat241_lines'] / t['build_plus241_lines'] > 7.9 for t in real)
        sections = elf_sections(bind(folder / 'schedule.o'))
        assert len(sections['.text.PO_NativeOamSchedule_Build'][1]) == 178
        assert len(sections['.text.PO_NativeOamSchedule_Line'][1]) == 368
        assert all(not sections.get(k, (0, b''))[1] for k in ('.data', '.bss', '.noinit', '.eeprom'))
        expected_size = 61218 if cc == 'avr' else 61216
        assert value['joint_allocated_flash_bytes'] == expected_size <= 61440
        joint = elf_sections(bind(folder / 'joint.elf'))
        _, current_names = load(folder / 'joint.elf')
        parent = ROOT / f'build/native-packed-glyph-decoder-{cc}-v145'
        old_joint = elf_sections(bind(parent / 'core-plus-glyph-raster.elf'))
        _, old_names = load(parent / 'core-plus-glyph-raster.elf')
        # New code has no flash constants and is appended after the old raster.
        # Preserve the entire aligned raster/control byte range and address.
        active = current_names['PO_NativeMaskRaster_Active']
        assert active == old_names['PO_NativeMaskRaster_Active']
        start = active - 6160
        assert start % 2048 == 0
        assert joint['.text'][1][start:start + 6176] == old_joint['.text'][1][start:start + 6176]
        assert not joint.get('.eeprom', (0, b''))[1]
        for key in ('game_frontend_integrated', 'pattern_fetch_or_MMC2_implemented',
                    'live_AVR_packet_producer_verified', 'full_frame_graphics_verified',
                    'full_application_fit_verified', 'physical_video_verified', 'field469_verified',
                    'whole_bout_pacing_verified', 'new_original_ROM_execution',
                    'production_selected', 'ship_eligible', 'goal_complete'):
            assert not value[key], key
    assert values[0]['line_cycle_histogram'] == values[1]['line_cycle_histogram']
    assert values[0]['build_cycle_histogram'] == values[1]['build_cycle_histogram']
    assert bind(ROOT / 'build/native-oam-schedule-avr-v146/schedule.bin') == bind(ROOT / 'build/native-oam-schedule-gcc16-v146/schedule.bin')
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    bind(Path(__file__)); bind(ROOT / 'docs/native_oam_schedule_v146.md')
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    result = dict(passed=True, component_only=True,
        prior_goal_turn='progress: complete compact case metadata and strict component raster fit',
        all64_first8_selection_verified=True, selection_rows_combined=139252,
        original_ROM_committed_fixtures=40, relocated_committed_fields_combined=80,
        cached_selection_reuses_verified=True, code_bytes=546, caller_state_bytes=152, static_SRAM_bytes=0,
        captured_selection_field_clocks=[23080, 27224], selection_stage_only=True,
        stage_speedup_over_flat_C_at_least=7.9, actual_full_field_speedup_verified=False,
        strict_component_joint_bytes={'avr': 61218, 'gcc16': 61216},
        original_raster_bytes_and_alignment_preserved=True,
        game_frontend_integrated=False, pattern_fetch_or_MMC2_implemented=False,
        live_AVR_packet_producer_verified=False, full_frame_graphics_verified=False,
        complete_flash_SRAM_SPI_allocation_verified=False, perfect_full_Mac_mechanics_verified=False,
        new_ROM_execution=False, physical_video_verified=False, field469_verified=False,
        whole_bout_pacing_verified=False, production_selected=False, new_release=False,
        ship_eligible=False, goal_complete=False, full_goal_complete=False,
        release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS OAM schedule aggregate:', len(bindings), 'bindings;139252 rows;cached first8 preserved', flush=True)


if __name__ == '__main__': main()
