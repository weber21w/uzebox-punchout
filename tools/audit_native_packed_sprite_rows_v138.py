#!/usr/bin/env python3
"""Bind compact ASM decoder, complete stencil coverage, PPU rows and budget."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativePackedSpriteRows_Draw'
EXPECTED = {'compiled_public_C_ABI_caller': 1, 'all65536_plane_pairs': 65536,
            'all_palette_and_flip_variants': 2048, 'count_overlap_and_edge_cases': 132,
            'invalid_count_guards': 223, 'unaligned_palette_guards': 255, 'null_guards': 3,
            'empty_null_records': 1, 'complete_legacy_stencil_normal_tired_random': 6120,
            'all_Mac_choice_stencils_normal_tired_random': 6304, 'all_edge_stencils': 876,
            'all_referee_clip_stencils_normal_tired': 44980, 'committed_ROM_snapshot_sprite_rows': 8960}


def main():
    output = ROOT / 'build/native-packed-sprite-rows-verification-v138.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == h, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for name, h in value['source_bindings'].items():bind(name, h)
        return value

    previous = report(ROOT / 'build/native-public-core-graphics-verification-v137.json')
    values = []
    for cc, joint_bytes in (('avr', 30670), ('gcc16', 31086)):
        folder = ROOT / f'build/native-packed-sprite-rows-{cc}-v138'
        v = report(folder / 'validation.json');values.append(v)
        assert v['compiler'] == cc and v['cases'] == EXPECTED and sum(EXPECTED.values()) == 135439
        assert v['decoder_flash_bytes'] == 196 and v['decoder_static_SRAM_bytes'] == 0 and v['decoder_stack_bytes'] == 2
        assert (v['caller_row_bytes'], v['caller_palette_bytes'], v['palette_alignment'], v['record_bytes']) == (263, 16, 256, 5)
        assert v['maximum_records'] == 32 and v['sprite_record_bound'] == 8
        assert v['maximum_sprite_wire_bytes_including_count'] == 41
        assert v['exact_cycles_by_record_count'] == {str(i): 17 if not i else 30 + 93 * i for i in range(33)}
        for name in ('all_decoder_code_in_ASM', 'compiled_public_header_C_ABI_caller_executed',
                     'transparent_and_opaque_cycle_paths_equal', 'no_palette_anchor_globals_or_SPI_access',
                     'exact_pixels_write_masks_ABI_stack_and_bounds',
                     'all58280_existing_graphics_draw_stencils_visible_pixels_compared',
                     'new_decoder_write_masks_exact_to_its_records', 'original_CHR_and_snapshots_unchanged',
                     'inherited_executed_ROM_captures', 'Mesen_checked_model_prerender_override_profile',
                     'independent_Python_packet_producer_only', 'linked_decoder_bytes_exact',
                     'old_graphics_sections_excluded_from_this_joint_link'):
            assert v[name], name
        for name in ('old77_clock_slot_ABI_preserved', 'new_original_ROM_execution', 'packet_producer_in_AVR',
                     'complete_graphics_replacement_verified', 'full_image_layout_verified',
                     'full_application_fit_verified', 'physical_video_timing_verified',
                     'full_line_background_SPI_audio_sync_budget_verified', 'whole_bout_pacing_verified',
                     'field469_verified', 'perfect_Mac_mechanics_verified', 'production_selected',
                     'runtime_integrated', 'ship_eligible', 'goal_complete', 'new_release'):
            assert not v[name], name
        assert v['old_graphics_recipes'] == 1530 and v['old_graphics_maximum_distinct_opaque_colors'] == 4
        assert v['old_larger_scratch_padding_writes_not_reproduced'] == 1372
        assert v['committed_height_row_counts'] == {'8': 5376, '16': 3584}
        fixtures = v['committed_ROM_snapshot_fixtures']
        assert len(fixtures) == 40 and {f['match'] for f in fixtures} == set(range(14))
        assert all(f['rows'] == 224 and f['height'] in (8, 16) for f in fixtures)
        assert v['seed'] == 0x46913801 and v['result_sha256'] == 'c6a3da520c78a8a7bda02d8139376be17efa1201c814ef1bc48262787e16fa33'
        raw = bind(folder / 'rows.bin');assert len(raw) == 196
        code, symbols = load(folder / 'rows.elf')
        assert not any(op in ('call', 'rcall', 'icall', 'eicall', 'in', 'out', 'lds', 'sts') for op, *_ in code.values())
        sections = elf_sections(bind(folder / 'rows.elf'))
        assert sections['.text'][1] == raw and not sections['.data'][1]
        # A pure ASM link may omit zero-length data/BSS boundary symbols.
        assert all(not sections.get(name, (0, b''))[1] for name in ('.data', '.bss', '.noinit'))
        joint = folder / 'core-plus-decoder.elf';_, names = load(joint)
        text = elf_sections(bind(joint))['.text'];at = names[ENTRY] - text[0]
        assert text[1][at:at + len(raw)] == raw
        loaded = map_sections(folder / 'core-plus-decoder.map')
        assert loaded == v['core_plus_decoder_sections'] and sum(s['bytes'] for s in loaded) == joint_bytes
        assert v['core_plus_decoder_flash_bytes'] == joint_bytes and joint_bytes < 61440
        assert {s['name'] for s in loaded} == {'.text', '.data'}
        command = json.loads(bind(folder / 'joint-command.json'))
        assert '-mmcu=atmega644' in command and '-flto' in command and '-nostdlib' in command
        assert any('--relax,--gc-sections,-e,PO_Frame,' in arg for arg in command)
        assert not any(token in arg for arg in command for token in ('no-check-sections', 'allow-multiple-definition', '--defsym', '-Ttext', '--script'))
    a, b = values
    assert bind(ROOT / 'build/native-packed-sprite-rows-avr-v138/rows.bin') == bind(ROOT / 'build/native-packed-sprite-rows-gcc16-v138/rows.bin')
    assert a['cases'] == b['cases'] and a['result_sha256'] == b['result_sha256']
    assert a['committed_ROM_snapshot_fixtures'] == b['committed_ROM_snapshot_fixtures']
    budget = report(ROOT / 'build/native-packed-rows-budget-v138.json')
    assert budget['accounting_only'] and budget['staged_packet_plus_full_row_rebuild_design_rejected']
    assert budget['output_and_packet_staging_and_background_operations_not_fused']
    assert not budget['whole_game_or_all_renderer_architectures_disproved'] and not budget['physical_scanline_execution']
    for row in budget['compilers']:
        assert row['optimistic_full_rebuild_CPU_cycles'] == 2138 and row['scanline_cycles'] == 1820
        assert row['excess_before_background_reads_sync_audio_wrappers'] == 318 and row['full_rebuild_design_rejected']
        assert row['illustrative_margin_before_other_work'] == 34 and not row['sparse_restore_design_runtime_or_deadline_verified']
    for path in (Path(__file__), ROOT / 'tools/test_native_packed_sprite_rows_v138.py',
                 ROOT / 'tools/packed_sprite_rows_v138.py', ROOT / 'tools/check_native_packed_rows_budget_v138.py',
                 ROOT / 'src/NativePackedSpriteRows.h', ROOT / 'src/NativePackedSpriteRows.s',
                 ROOT / 'docs/native_packed_sprite_rows_v138.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    result = dict(passed=True, component_only=True, decoder_in_ASM=True, decoder_flash_bytes=196,
                  checks_per_compiler=135439, combined_checks=270878,
                  same_decoded_graphics_stencils_and_captured_sprite_rows=True,
                  staged_full_row_rebuild_rejected=True, runtime_integrated=False,
                  complete_graphics_replacement_verified=False, physical_raster_timing_verified=False,
                  full_application_fit_verified=False, field469_verified=False, whole_bout_pacing_verified=False,
                  perfect_full_Mac_mechanics_verified=False, production_selected=False,
                  full_goal_complete=False, goal_complete=False, ship_eligible=False, new_release=False,
                  release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS compact decoder verification:', len(bindings), 'bindings;270878 checks; full-row raster design rejected', flush=True)


if __name__ == '__main__':main()
