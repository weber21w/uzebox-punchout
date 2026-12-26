#!/usr/bin/env python3
"""Bind assembly sealed Get, real SPI/raster tests and mask geometry audit."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-motion-verification-v69.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == digest, path
        assert bindings.get(str(path.resolve()), digest) == digest, path
        bindings[str(path.resolve())] = digest
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed'], path
        for name, digest in value['source_bindings'].items():
            bind(Path(name), digest)
        return value

    prior = report(ROOT / 'build/native-motion-verification-v68.json')
    allocation = report(ROOT / 'build/native-foreground-cache-allocated-v67/validation.json')
    assert allocation['capacity'] == 131072 and allocation['profiles'] == 14
    assert allocation['minimum_free_bytes'] == 485
    comparisons = []
    for cc, before, after in (
        ('avr', [658150, 658147, 357830, 357944, 223183],
         [647103, 647100, 355381, 355495, 223183]),
        ('gcc16', [619869, 619860, 341347, 340873, 215094],
         [610778, 610769, 339424, 338950, 215094]),
    ):
        old = report(ROOT / f'build/native-source-pair-video-{cc}-v66/validation.json')
        video = report(ROOT / f'build/native-source-get-video-{cc}-v69/validation.json')
        fuzz = report(ROOT / f'build/native-source-get-differentials-{cc}-v69/validation.json')
        assert [c['preparation_clocks'] for c in old['cases']] == before
        assert [c['preparation_clocks'] for c in video['cases']] == after
        assert all(a <= b for a, b in zip(after, before)) and after[0] < before[0]
        assert video['assembly_sealed_Get'] and video['assembly_row_coordinator']
        assert video['paired_cache'] and video['cache_state_bytes'] == 42
        assert video['workspace_bytes'] == 448 and video['allocated_SPI_image_bytes'] == 131072
        assert video['paired_cold_fill_cases'] == 28 and video['row_coordinator_differential_cases'] == 3584
        assert video['differential_profiles'] == 14 and video['row_coordinator_transfer_faults'] == 12
        assert video['atomic_command_cache_publication'] and video['minimum_SPI_read_gap'] >= 17
        assert video['base_pose_graphics_only'] and video['synthetic_upper_and_crowd']
        assert video['deadline_rejection']['detected'] and not video['deadline_rejection']['published']
        assert not video['whole_game_preparation_deadline_verified']
        assert not video['original_ROM_gameplay_pixels_verified']
        assert len(video['old_front_failure_replays']) == 2
        for case in video['cases']:
            assert case['exact_video_sync_audio'] and case['field_clocks'] == 352833
            assert case['old_front_sources_unchanged'] and case['hidden_seed_complete_source']
        for case in video['old_front_failure_replays']:
            assert case['actual_partial_pixel_write'] and case['old_front_video_sync_audio_unchanged']
            assert case['failed_preparation_unpublished'] and case['dirty_recovery_verified']
            assert case['recovery_unpublished'] and case['cycles'] == 352833 and case['pixels'] == 46272
        assert fuzz['profiles'] == 14 and fuzz['Get_differentials'] == 3584
        assert (fuzz['hits'], fuzz['misses'], fuzz['invalids']) == (1546, 778, 1260)
        assert fuzz['actual_transfer_faults'] == 168 and fuzz['full_SPI_trace_and_pixels_identical']
        assert fuzz['ABI_and_memory_guards'] and fuzz['bounded_cyclic_chains']
        assert fuzz['assembly_saved_bytes'] == 6 and fuzz['new_static_SRAM_bytes'] == fuzz['new_SPI_bytes'] == 0
        assert fuzz['ASM_clocks'] < fuzz['C_clocks']
        for value in (video, fuzz):
            assert value['component_only'] and not value['runtime_integrated'] and not value['ship_eligible']
        comparisons.append(dict(compiler=cc,prior_preparation_clocks=before,
                                preparation_clocks=after,cold_saving_clocks=before[0]-after[0],
                                Get_differentials=3584,actual_Get_transfer_faults=168,
                                Get_ASM_clocks=fuzz['ASM_clocks'],Get_C_clocks=fuzz['C_clocks']))
    audit = report(ROOT / 'build/native-mask22-investigation-v69/validation.json')
    assert audit['audit_only'] and audit['original_OAM_and_legacy_scalar']
    assert audit['nonzero_source_rows'] == 108
    assert audit['planner_counts'] == {'19': {'zero': 36, 'expand': 108}, '22': {'zero': 36, 'expand': 108}}
    assert audit['hypothetical_22_byte_mask_has_no_sample_coverage_gain']
    assert not audit['complete_22_byte_schedule_verified'] and not audit['all_22_byte_schedules_ruled_out']
    assert audit['masked_fast_two_clock_operations'] + audit['full_erase_extra_two_clock_operations'] > audit['available_two_clock_slots']
    bind(ROOT / 'dist/128k/PUNCHOUT.UZE', prior['release_sha256'])
    for path in (Path(__file__), ROOT / 'docs/native_source_get.md'):
        bind(path)
    result = dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
                  previous_checkpoint='native-motion-verification-v68.json',
                  release_sha256=prior['release_sha256'],capacity=131072,minimum_free_bytes=485,
                  assembly_sealed_Get_implemented=True,assembly_Get_saved_bytes=6,
                  new_static_SRAM_bytes=0,new_SPI_bytes=0,comparisons=comparisons,
                  masked22_geometry_audit=True,validated_masked22_runtime=False,
                  all_performance_critical_elements_in_assembly=False,full_native_frontend_integrated=False,
                  full_target_flash_fit_verified=False,full_target_SRAM_and_stack_verified=False,
                  physical_IRQ_SPI_admission_verified=False,field469_handoff_verified=False,
                  whole_bout_pacing_verified=False,whole_game_preparation_deadline_verified=False,
                  original_native_composited_fight_pixels_verified=False,
                  packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS v69:',len(bindings),'bindings; assembly Get + raster/fault checks; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
