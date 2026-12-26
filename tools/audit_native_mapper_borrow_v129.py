#!/usr/bin/env python3
"""Freeze rejected mapper candidates and measured reason for changing target."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-mapper-borrow-verification-v129.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path))
        assert value['passed']
        for path, digest in value['source_bindings'].items():
            if path in bindings:assert bindings[path] == digest, path
            else:bind(path, digest)
        return value

    previous = report(ROOT / 'build/native-streaming-admitted-verification-v128.json')
    assert not previous['goal_complete'] and not previous['ship_eligible']
    digests, comparisons = [], []
    for cc in ('avr', 'gcc16'):
        unit = report(ROOT / f'build/native-mapper-borrow-unit-{cc}-v129/validation.json')
        assert not unit['smoke_only'] and not unit['production_selected']
        assert unit['cases'] == 823 and unit['latch_comparisons'] == 197520
        assert unit['counts'] == {'first-eight-all-Y': 480, 'fuzz': 256, 'captured': 84, 'Sandman-hot': 3}
        assert unit['actual_AVR_and_physical_stack'] and unit['original_full_AVR_and_independent_fetches_compared']
        assert unit['all_240_latches_and_foreground_groups_and_events_exact']
        assert unit['saved_registers_zero_register_stack_OAM_and_bounds_verified']
        assert not unit['snapshot_protocol_integration_verified'] and not unit['actual_kernel_SPI_executed']
        assert unit['background_lookup_is_counted_mock'] and not unit['new_original_ROM_execution']
        assert unit['seed_metadata_guards'] == 9 and unit['logical_fault_cases'] == 6
        assert unit['preparation_fault_cases'] == 6 and unit['fresh_epoch_recoveries'] == 12
        assert unit['stack_bytes']['PO_NativeFieldBorrow_Begin'] == 23
        hot = [t for t in unit['timings'] if t['kind'] == 'Sandman-hot']
        assert len(hot) == 3
        assert [t['dirty_lines'] for t in hot] == [32, 32, 64]
        assert [t['saved_including_mask'] for t in hot] == [-319, -319, -3780]
        assert all(t['critical_total_saved'] == (-5144 if cc == 'avr' else -5174) for t in hot)
        profile = {'PO_NativeFieldBatch_Begin': 1117, 'PO_Profile_SpriteCounts': 10989,
                   'PO_Profile_Background': 578, 'PO_Profile_ForegroundGroups': 3847,
                   'PO_Profile_Events': 2898, 'PO_Profile_Publish': 74}
        assert all(t['full'] == 19503 and t['original_instruction_profile'] == profile for t in hot)
        assert sum(profile.values()) == 19503
        comparisons.append(dict(compiler=cc, input_pairs=823, every_output_line_compared=True,
                                seed_and_mask_snapshot_protocol_integrated=False, hot_comparison=hot,
                                profile=profile, group_and_event_cycles=6745, selected=False))
        digests.append(unit['result_sha256'])
    assert len(set(digests)) == 1 and digests[0] == 'faae6108e8ed213a16b31799dc0761cbb556ef10fdae2639f27456c7398c1bdf'
    for path in (Path(__file__), ROOT / 'src/NativeMapperDirty240.s',
                 ROOT / 'tools/generate_native_mapper_borrow_v129.py', ROOT / 'tools/test_native_mapper_borrow_v129.py',
                 ROOT / 'docs/native_mapper_borrow_v129.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, previous_goal_turn='progress', component_only=True, prototype_only=True,
                  production_selected=False, goal_complete=False, ship_eligible=False, new_release=False,
                  snapshot_seed_and_current_background_candidates_rejected_for_Sandman_regression=True,
                  original_full_mapper_and_independent_fetch_semantics_verified=True,
                  snapshot_protocol_integration_verified=False, actual_kernel_SPI_executed=False,
                  real_game_timing_graphics_and_Mac_fidelity_still_incomplete=True,
                  next_target='combine the existing 6745-cycle foreground group/event bookkeeping',
                  comparison=comparisons, unit_result_sha256=digests[0], release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS rejected mapper experiment checkpoint:', len(bindings), 'bindings; exact 823 fields/compiler;',
          'both Sandman candidates slower; full goal INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
