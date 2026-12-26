#!/usr/bin/env python3
"""Bind command-overlap, compact slots, original vectors and actual fit limits."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-mask-stream-fused-verification-v143.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for name, h in value['source_bindings'].items():
            if name in bindings:assert bindings[name] == h, name
            else:bind(name, h)
        return value

    previous = report(ROOT / 'build/native-mask-stream-verification-v142.json')
    values = []
    for cc in ('avr', 'gcc16'):
        folder = ROOT / f'build/native-mask-stream-fused-{cc}-v143';v = report(folder / 'validation.json');values.append(v)
        old = report(ROOT / f'build/native-mask-stream-{cc}-v142/validation.json')
        expected = {key + '_128': count for key, count in old['cases'].items()}
        expected.update({key + '_64': count for key, count in old['cases'].items()
                         if key not in ('exact76byte_next_packet', '77byte_packet_underflow_without_publication')})
        expected.update(exact64byte_next_packet_128=1, exact64byte_next_packet_64=1,
                        **{'65byte_packet_retained_in128byte_slots_128': 1})
        assert v['cases'] == expected and v['total_cases'] == 845
        assert v['compiler'] == cc and v['seed'] == 0x46914201 and not v['smoke_only']
        assert (v['rendered_rows'], v['later_rows_from_SPI_count'], v['underflow_cases']) == (16213, 15370, 7)
        assert v['by_slot'] == {'64':dict(cases=421, rows=8104, streamed_rows=7684, underflows=3),
                                '128':dict(cases=424, rows=8109, streamed_rows=7686, underflows=4)}
        assert (v['row_edge_cycles'], v['HSYNC_width'], v['first_pixel_from_HSYNC'], v['black_from_HSYNC']) == (1820, 136, 214, 1649)
        assert (v['active_cycles'], v['peak_stack_bytes'], v['minimum_SPI_read_gap']) == (1463, 21, 16)
        assert v['tested_SPI_slot_bytes'] == [64, 128] and v['static_SRAM_bytes'] == 0
        assert v['fixture_audio_BSS_bytes'] == 2 and v['fixture_palette_disjoint_from_audio_BSS']
        assert v['contiguous_CPU_work_cycles'] == [48] and v['current_work_window_is_wait']
        assert v['command_overlap_mask_preparation_cycles'] == 48 * v['rendered_rows'] == 778224
        assert v['compact_slot_cross_boundary_read_bytes'] == 67340
        assert v['frozen142_vectors128_digest'] == old['result_sha256'] == 'b517f67f5d9537c5da24b856d7b6ec518f896b92c293dcd3afaf4dc6e7542fe2'
        assert v['baseline128_result_sha256'] == '057fcb872abe2418a41d5a4aabaf6e5990a7c8158df55ea9d672a12a279222d5'
        assert v['compact64_result_sha256'] == '617fc8016bed1000ab0ebd13f4fe83b518077b13237a6925397c20aefc3e1dc3'
        for key in ('later_rows_from_timed_SPI', 'underflow_checked_before_publication',
                    'every_streamed_mask_and_literal_has_prior_SPI_store_of_same_row',
                    'original_HSYNC_APU_executed_and_compared', 'trusted_length_metadata'):
            assert v[key], key
        for key in ('live_packet_producer_verified', 'complete_current_graphics_verified',
                    'complete_game_memory_allocation_verified', 'full_application_fit_verified',
                    'physical_video_verified', 'field469_verified', 'whole_bout_pacing_verified',
                    'production_selected', 'ship_eligible', 'goal_complete', 'new_release'):
            assert not v[key], key
        assert v['historical_full_height_cases'] == old['historical_full_height_cases']
        raw = bind(folder / 'stream.bin');assert len(raw) == 8454
        assert hashlib.sha256(raw).hexdigest() == '85a99f410aab70210582fc4a22ee1ddf6a246eb8cacf8de72b016c1af39d495e'
        sections = elf_sections(bind(folder / 'stream.elf'));assert sections['.text'][1] == raw
        assert len(sections['.bss'][1]) == 2 and not sections.get('.data', (0, b''))[1]
        assert not sections.get('.eeprom', (0, b''))[1]
        obj = elf_sections(bind(folder / 'NativeMaskStreamFused.o'))
        assert len(obj['.text.PO_NativeMaskStreamFused_Rows'][1]) == 170
        assert all(not obj.get(k, (0, b''))[1] for k in ('.data', '.bss', '.noinit'))
        renderer = elf_sections(bind(folder / 'NativeMaskRaster.o'))
        prior_renderer = elf_sections(bind(ROOT / f'build/native-mask-stream-{cc}-v142/NativeMaskRaster.o'))
        for key in ('.text.PO_NativeMaskRaster', '.text.PO_NativeMaskRaster_Control'):
            assert renderer[key][1] == prior_renderer[key][1]
        _, names = load(folder / 'stream.elf')
        for key in ('PO_NativeMaskStreamFused_Rows', 'PO_NativeMaskStreamFused_WorkBegin',
                    'PO_NativeMaskStreamFused_WorkEnd', 'hsync_pulse', 'update_sound'):
            assert key in names
    assert values[0]['by_slot'] == values[1]['by_slot']
    assert bind(ROOT / 'build/native-mask-stream-fused-avr-v143/stream.bin') == bind(ROOT / 'build/native-mask-stream-fused-gcc16-v143/stream.bin')
    budget = report(ROOT / 'build/native-mask-slot-budget-v143.json');assert len(budget['cases']) == 14
    assert (budget['compact224_two_field_slot_bytes'], budget['compact224_two_field_guarded_bytes'],
            budget['compact144_two_field_slot_bytes'], budget['compact144_two_field_guarded_bytes'],
            budget['old224_two_field_slot_bytes']) == (28800, 28824, 18560, 18584, 57600)
    assert budget['all14_existing_images_unchanged'] and budget['existing_live_regions_preserved']
    assert not budget['existing_assets_or_graphics_retired'] and not budget['new_runtime_layout_allocated']
    assert not budget['full_application_fit_verified'] and not budget['full_current_scene_palette_coverage']
    for rows, total_fits in ((144, 4), (224, 1)):
        cases = [next(b for b in c['budgets'] if b['rows'] == rows and b['stride'] == 64) for c in budget['cases']]
        assert sum(c['total_free_space_sufficient'] for c in cases) == total_fits
        assert not any(c['current_holes_hold_two_contiguous_fields'] for c in cases)
    assert min(c['free_bytes'] for c in budget['cases']) == 2617
    palettes = budget['fixed_role_palette_inventory'];assert len(palettes) == 14
    assert min(p['fixed_opponent_plus_Mac_roles'] for p in palettes) == 8
    assert max(p['fixed_opponent_plus_Mac_roles'] for p in palettes) == 10
    assert all(p['historical_palette_color_pairs'] == 5 and p['fixed_roles_missing_from_historical_palette'] for p in palettes[2:])
    assert not any(p['includes_full_referee_HUD_crowd_or_scene_palette'] for p in palettes)
    for path in (Path(__file__), ROOT / 'src/NativeMaskStreamFused.s', ROOT / 'src/NativeMaskStreamFused.h',
                 ROOT / 'tools/test_native_mask_stream_fused_v143.py', ROOT / 'tools/probe_native_mask_slot_budget_v143.py',
                 ROOT / 'docs/native_mask_stream_fused_v143.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    result = dict(passed=True, component_only=True, cases_per_compiler=845, combined_cases=1690,
                  combined_rendered_rows=32426, combined_later_rows_from_SPI=30740,
                  contiguous_CPU_work_window_cycles=48, current_work_window_is_wait=True,
                  command_and_mask_preparation_overlap_executed=True,
                  compact64_and_extended128_slots_executed=True,
                  original142_vectors_preserved=True, pixels_sync_audio_and_stream_ownership_verified=True,
                  compact224_double_cache_slot_bytes=28800, compact224_double_cache_guarded_bytes=28824,
                  current_image_holes_fit_compact_double_cache=False, full_current_graphics_coverage=False,
                  full_current_scene_palette_coverage=False, new_layout_allocated=False,
                  live_AVR_packet_producer_verified=False, full_application_fit_verified=False,
                  new_ROM_execution=False, physical_video_verified=False, field469_verified=False,
                  whole_bout_pacing_verified=False, perfect_full_Mac_mechanics_verified=False,
                  production_selected=False, ship_eligible=False, new_release=False,
                  goal_complete=False, full_goal_complete=False, release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS fused mask stream audit:', len(bindings), 'bindings;1690 cases;48-clock window;64/128 slots', flush=True)


if __name__ == '__main__':main()
