#!/usr/bin/env python3
"""Bind original-ROM lineage, executed typed stencils, strict fit and open gates."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-tagged-glyphs-verification-v144.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve(); raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        assert expected is None or sha == expected, path
        assert bindings.get(str(path), sha) == sha, path
        bindings[str(path)] = sha
        return raw

    def report(path):
        value = json.loads(bind(path)); assert value['passed'], path
        for path, sha in value['source_bindings'].items():
            if path in bindings: assert bindings[path] == sha, path
            else: bind(path, sha)
        return value

    previous = report(ROOT / 'build/native-mask-stream-fused-verification-v143.json')
    values = []
    for cc in ('avr', 'gcc16'):
        catalog = report(ROOT / f'build/native-tagged-glyphs-{cc}-v144/validation.json')
        assert catalog['compiler'] == cc and catalog['seed'] == 0x46914401
        assert (catalog['base_stencils'], catalog['source_tag_executions'], catalog['source_regression_total']) == (3671, 11013, 58280)
        assert (catalog['semantic_roles'], catalog['unique_records'], catalog['catalog_bytes'],
                catalog['case_map_bytes'], catalog['role_dictionary_bytes'], catalog['total_catalog_runtime_bytes']) == (12, 1947, 13410, 11013, 24, 24447)
        assert catalog['offset_directory_is_diagnostic_only']
        assert catalog['source_colors_and_opacity_exact'] and catalog['palette_role_provenance_preserved']
        folder = ROOT / f'build/native-tagged-decoder-{cc}-v144'
        value = report(folder / 'validation.json'); values.append(value)
        assert value['compiler'] == cc and value['seed'] == 0x46914402
        assert value['all_case_ids_executed'] == 3671 and value['executed_old_new_comparisons'] == 58280
        assert value['cases'] == dict(actual_ASM_palette_builds=6652, legacy=6120, Mac=6304,
            edge=876, referee_clips=44980, primitive_and_guard_cases=2834,
            invalid_case_directory_guards=726, palette_pointer_guards=4,
            malformed_dictionary_guards=3, compiled_public_C_caller=1)
        for key in ('exact_visible_pixels_and_opacity', 'actual_ASM_role_resolution',
                    'flash_case_directory_executed', 'whole_memory_guards', 'flash_read_bounds', 'C_ABI_preserved'):
            assert value[key], key
        assert value['palette_host_sources_provided']
        assert value['static_SRAM_bytes'] == 0
        assert value['direct_draw_stack_bytes'] == 2 and value['case_draw_stack_bytes'] == 6
        assert sum(value['case_draw_cycle_histogram'].values()) == 58280
        assert sum(value['palette_cycles'].values()) == 6652
        assert value['component_flash_bytes'] == len(bind(folder / 'glyph.bin'))
        for key in ('game_OAM_or_pose_selector_implemented', 'full_frame_graphics_verified',
                    'field469_verified', 'whole_bout_pacing_verified', 'full_application_fit_verified',
                    'production_selected', 'ship_eligible', 'goal_complete'):
            assert not value[key], key
        component = elf_sections(bind(folder / 'glyph.o'))
        assert {name: len(raw) for name, (_, raw) in component.items() if name.startswith('.text.')} == {
            '.text.PO_NativeTaggedGlyph_Draw': 210, '.text.PO_NativeTaggedGlyph_DrawCase': 54,
            '.text.PO_NativeTaggedGlyph_BuildPalette': 100}
        # Linker relaxation saves two bytes at the nested CALL. An odd-sized
        # catalog requires one alignment byte before instruction sections.
        assert value['component_code_and_alignment_bytes'] == 364 - 2 + 1 == 363
        assert all(not component.get(key, (0, b''))[1] for key in ('.data', '.bss', '.noinit', '.eeprom'))
        assert len(value['joint_links']) == 2
        for item in value['joint_links']:
            assert item['flash_load_end'] == max(s['load_address'] + s['bytes'] for s in item['sections'])
            assert item['allocated_flash_bytes'] == sum(s['bytes'] for s in item['sections'])
        core, raster = value['joint_links']
        assert core['strict_61440_link_passed'] and core['relocated_stencil_cases'] == 7342
        assert core['allocated_flash_bytes'] <= 61440 and core['flash_load_end'] <= 61440
        assert raster['name'] == 'core-plus-glyph-raster'
        if raster['strict_61440_link_passed']:
            assert raster['relocated_stencil_cases'] == 7342 and raster['flash_load_end'] <= 61440
        else:
            assert raster['flash_load_end'] > 61440 and raster['excess_bytes'] == raster['flash_load_end'] - 61440
            assert raster['relocated_stencil_cases'] == 0
        assert not any(x['full_application'] for x in value['joint_links'])
    assert values[0]['result_sha256'] == values[1]['result_sha256']
    assert values[0]['case_draw_cycle_histogram'] == values[1]['case_draw_cycle_histogram']
    for name in ('catalog.bin', 'case-map.bin', 'roles.bin'):
        assert bind(ROOT / f'build/native-tagged-glyphs-avr-v144/{name}') == bind(ROOT / f'build/native-tagged-glyphs-gcc16-v144/{name}')
    assert bind(ROOT / 'build/native-tagged-decoder-avr-v144/glyph.bin') == bind(ROOT / 'build/native-tagged-decoder-gcc16-v144/glyph.bin')
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    for path in (Path(__file__), ROOT / 'docs/native_tagged_glyphs_v144.md'):
        bind(path)
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    result = dict(passed=True, component_only=True, prior_goal_turn='progress: disk cleanup completed and verified',
        complete_compiled_stencil_cases_per_compiler=3671, old_new_comparisons_combined=116560,
        catalog_runtime_bytes=24447, component_flash_bytes=values[0]['component_flash_bytes'],
        actual_AVR_palette_and_flash_case_decode_verified=True,
        old_colors_tired_roles_and_opaque_zero_preserved=True,
        strict_component_links={cc: v['joint_links'] for cc, v in zip(('avr', 'gcc16'), values)},
        full_game_OAM_or_pose_selector_implemented=False, live_full_frame_packet_producer_verified=False,
        full_application_flash_SRAM_and_SPI_fit_verified=False, full_frame_graphics_verified=False,
        new_ROM_execution=False, perfect_full_Mac_mechanics_verified=False, physical_video_verified=False,
        field469_verified=False, whole_bout_pacing_verified=False, production_selected=False,
        new_release=False, ship_eligible=False, goal_complete=False, full_goal_complete=False,
        release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS tagged glyph aggregate:', len(bindings), 'bindings;116560 old/new comparisons', flush=True)


if __name__ == '__main__': main()
