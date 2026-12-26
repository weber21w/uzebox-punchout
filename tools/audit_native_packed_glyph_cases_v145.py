#!/usr/bin/env python3
"""Verify complete packed metadata, exact pixels, relocated output and real fit."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-packed-glyph-cases-verification-v145.json'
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

    previous = report(ROOT / 'build/native-tagged-glyphs-verification-v144.json')
    decoder_values = []; raster_values = []
    expected_cases = dict(actual_ASM_palette_builds=6652, legacy=6120, Mac=6304, edge=876,
        referee_clips=44980, primitive_and_guard_cases=2834, invalid_case_directory_guards=726,
        palette_pointer_guards=4, malformed_dictionary_guards=3, compiled_public_C_caller=1)
    for cc in ('avr', 'gcc16'):
        data_dir = ROOT / f'build/native-packed-glyph-cases-{cc}-v145'
        packed = report(data_dir / 'validation.json')
        assert packed['compiler'] == cc and packed['case_count'] == 3671
        assert (packed['case_map_bytes'], packed['case_guard_bytes'], packed['saved_case_bytes'], packed['catalog_runtime_bytes']) == (9203, 3, 1810, 22637)
        assert packed['all_offsets_and_anchors_exact'] and packed['glyph_and_color_role_bytes_unchanged']
        assert [(f['kind'], f['count'], f['width'], f['byte_offset'], f['bytes']) for f in packed['families']] == [
            ('legacy', 1530, 22, 0, 4208), ('Mac', 1576, 19, 4208, 3743),
            ('edge', 219, 14, 7951, 384), ('referee', 346, 20, 8335, 865)]
        assert bind(data_dir / 'case-map.bin')[-3:] == bytes(3)
        for name in ('catalog.bin', 'roles.bin'):
            assert bind(data_dir / name) == bind(ROOT / f'build/native-tagged-glyphs-{cc}-v144/{name}')
        folder = ROOT / f'build/native-packed-glyph-decoder-{cc}-v145'
        value = report(folder / 'validation.json'); decoder_values.append(value)
        old = report(ROOT / f'build/native-tagged-decoder-{cc}-v144/validation.json')
        assert value['cases'] == expected_cases and value['seed'] == old['seed']
        assert value['result_sha256'] == old['result_sha256'] == '78b78e8b3b10c257c466e8acd3c497d68be2bb510dd5797340b6b56bec1e8309'
        assert value['all_case_ids_executed'] == 3671 and value['executed_old_new_comparisons'] == 58280
        assert value['component_flash_bytes'] == 23170 and value['catalog_runtime_bytes'] == 22637
        assert value['component_code_and_alignment_bytes'] == 533 and value['static_SRAM_bytes'] == 0
        assert value['case_draw_stack_bytes'] == value['peak_observed_stack_including_C_fixture'] == 8
        assert (value['case_draw_cycle_min'], value['case_draw_cycle_max']) == (121, 867)
        assert value['palette_cycles'] == {'300': 6652}
        assert sum(value['case_draw_cycle_histogram'].values()) == 58280
        for key in ('exact_visible_pixels_and_opacity', 'actual_ASM_role_resolution', 'flash_case_directory_executed',
                    'whole_memory_guards', 'flash_read_bounds', 'C_ABI_preserved'):
            assert value[key], key
        case_sections = elf_sections(bind(folder / 'case.o'))
        assert len(case_sections['.text.PO_NativePackedGlyph_DrawCase'][1]) == 224
        assert all(not case_sections.get(k, (0, b''))[1] for k in ('.data', '.bss', '.noinit', '.eeprom'))
        _, symbols = load(folder / 'glyph.elf')
        assert 'PO_NativeTaggedGlyph_DrawCase' not in symbols
        for label, offset in (('Legacy', 0), ('Mac', 4208), ('Edge', 7951), ('Referee', 8335)):
            assert symbols['PO_NativePackedGlyph_' + label] - symbols['PO_NativePackedGlyph_Cases'] == offset
        assert len(value['joint_links']) == 2
        for item in value['joint_links']:
            assert item['strict_61440_link_passed'] and item['relocated_stencil_cases'] == 7342
            assert item['excess_bytes'] == 0 and not item['full_application']
            assert item['flash_load_end'] == max(s['load_address'] + s['bytes'] for s in item['sections']) <= 61440
            assert item['allocated_flash_bytes'] == sum(s['bytes'] for s in item['sections'])
        assert [item['allocated_flash_bytes'] for item in value['joint_links']] == ([53646, 60672] if cc == 'avr' else [54060, 60670])
        rf = ROOT / f'build/native-packed-glyph-raster-{cc}-v145'
        raster = report(rf / 'validation.json'); raster_values.append(raster)
        assert raster['cases'] == dict(actual_semantic_stencils=3671, normal=3671, tired=3671)
        assert raster['strict61440_joint_with_harness'] and raster['public_core_and_all_catalog_APIs_retained']
        assert raster['normal_tired_stencil_pixels_and_opaque_zero_preserved'] and raster['relocated_raster_executed']
        assert raster['allocated_flash_bytes'] == raster['flash_load_end'] <= 61440
        assert (raster['active_cycles'], raster['pixel_cycles'], raster['first_pixel_from_active'], raster['black_from_active']) == (1463, 6, 18, 1453)
        assert raster['modeled_minimum_SPI_read_gap'] == 16 and raster['peak_raster_stack_bytes'] in (15, 17)
        assert raster['host_packet_serialization'] and raster['synthetic_blue_background']
        for obj in (value, raster):
            for key in ('full_frame_graphics_verified', 'full_application_fit_verified', 'field469_verified',
                        'whole_bout_pacing_verified', 'production_selected', 'ship_eligible', 'goal_complete'):
                assert not obj[key], key
        assert not raster['live_AVR_packet_producer_verified'] and not raster['game_OAM_selection']
    assert decoder_values[0]['case_draw_cycle_histogram'] == decoder_values[1]['case_draw_cycle_histogram']
    assert raster_values[0]['result_sha256'] == raster_values[1]['result_sha256']
    for name in ('catalog.bin', 'case-map.bin', 'roles.bin'):
        assert bind(ROOT / f'build/native-packed-glyph-cases-avr-v145/{name}') == bind(ROOT / f'build/native-packed-glyph-cases-gcc16-v145/{name}')
    assert bind(ROOT / 'build/native-packed-glyph-decoder-avr-v145/glyph.bin') == bind(ROOT / 'build/native-packed-glyph-decoder-gcc16-v145/glyph.bin')
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    bind(Path(__file__)); bind(ROOT / 'docs/native_packed_glyph_cases_v145.md')
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    result = dict(passed=True, component_only=True, prior_goal_turn='progress: typed compact graphics catalog and exact old/new execution',
        case_map_bytes=9203, directory_bytes_saved=1810, component_bytes_saved=1640,
        component_flash_bytes=23170, all3671_case_entries_retained=True,
        old_new_comparisons_combined=116560, relocated_case_draws_combined=29368,
        relocated_stencil_raster_rows_combined=14684,
        strict_core_catalog_raster_bytes={'avr': 60672, 'gcc16': 60670},
        strict_core_catalog_raster_with_harness_bytes={cc: v['allocated_flash_bytes'] for cc, v in zip(('avr', 'gcc16'), raster_values)},
        strict_component_flash_gap_closed_both_compilers=True,
        original_palette_roles_graphics_and_opaque_zero_preserved=True,
        packed_lookup_CPU_cost_measured=True, raster_active_cycles=1463, pixel_cycles=6,
        host_packet_serialization=True, synthetic_blue_background=True,
        live_AVR_packet_producer_verified=False, full_game_OAM_selection=False,
        full_application_flash_SRAM_SPI_fit_verified=False, full_frame_graphics_verified=False,
        new_ROM_execution=False, perfect_full_Mac_mechanics_verified=False, physical_video_verified=False,
        field469_verified=False, whole_bout_pacing_verified=False, production_selected=False,
        new_release=False, ship_eligible=False, goal_complete=False, full_goal_complete=False,
        release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS packed case aggregate:', len(bindings), 'bindings;component flash gap closed;14684 raster rows', flush=True)


if __name__ == '__main__': main()
