#!/usr/bin/env python3
"""Bind resident script storage, actual gameplay/ROM equivalence and CPU cost."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
import fuzz_fight_states as fuzz
from generate_native_resident_frame_scripts_v134 import transform
from pose_avr_test_cpu import load
from verify_native_v86 import direction_inputs

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-resident-frame-verification-v134.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for path, digest in value['source_bindings'].items():
            if path in bindings:assert bindings[path] == digest, path
            else:bind(path, digest)
        return value

    previous = report(ROOT / 'build/native-fg-finish-verification-v133.json')
    # The old checkpoint remains historical evidence. Exactly one explanatory
    # document was subsequently updated and is already bound at its current
    # bytes by v133. Require every historical executable/runtime/test binding
    # to remain exact; record both versions of this document explicitly.
    mechanics = json.loads(bind(ROOT / 'build/native-motion-verification-v86.json'))
    assert mechanics['passed']
    superseded = []
    for path, digest in mechanics['source_bindings'].items():
        if path in bindings and bindings[path] != digest:
            assert path == str(ROOT / 'docs/native_actor_admission.md'), path
            superseded.append(dict(path=path, historical_sha256=digest, current_sha256=bindings[path],
                                   runtime_or_test_source=False))
            bind(path, bindings[path])
        else:
            bind(path, digest)
    assert len(superseded) == 1
    assert not previous['goal_complete'] and not previous['ship_eligible'] and not mechanics['goal_complete']
    comparisons, reports = [], {}
    for cc, flash, oldflash in (('avr', 30136, 43034), ('gcc16', 30650, 43288)):
        folder = ROOT / f'build/native-resident-frame-core-{cc}-v134'
        baseline = ROOT / f'build/native-mac-core-asm-{cc}-v86'
        build, old = report(folder / 'validation.json'), report(baseline / 'validation.json')
        assert build['flash_bytes'] == flash and old['flash_bytes'] == oldflash
        assert build['resident_original_frame_scripts'] and build['generic_C_sources_unchanged']
        assert build['flash_script_array_bytes_removed'] == 12767 and build['additional_SPI_allocation'] == 0
        assert build['private_VM_streams_from_six_resident_ROM_bank_factories']
        assert not build['full_native_video'] and not build['production_selected'] and not build['complete_application_fit_verified']
        for name in [f'PunchOutBank{bank}FrameCommands.c' for bank in range(6)] + ['PunchOutFrameCommandVM.c']:
            assert bind(folder / name).decode() == transform(bind(baseline / name).decode(), name), name
        for path in baseline.glob('*.c'):
            if path.name not in [f'PunchOutBank{bank}FrameCommands.c' for bank in range(6)] + ['PunchOutFrameCommandVM.c']:
                assert bind(folder / path.name) == bind(path), path.name
        residency = json.loads(bind(folder / 'resident-frame-scripts.json'))
        assert residency['passed'] and residency['source_ROM_bytes_exact'] and residency['all42_existing_images_unchanged']
        assert residency['distinct_flash_array_bytes'] == 12767 and residency['additional_SPI_allocation'] == 0
        assert len(residency['cases']) == 42 and sum(r['bytes'] for r in residency['cases']) == 94215
        program, symbols = load(folder / 'core.elf')
        assert not any('kFrameScriptBank' in n for n in symbols)
        assert symbols['PO_MacSequence_Frame'] == symbols['PO_NativePackedMacSequence_Frame']
        assert symbols['PO_Input_Poll'] == symbols['PO_NativeMacPackedInput_Poll']
        assert any(op in ('call', 'rcall') and target == symbols['PO_MacSequence_Frame'] for op, args, width, target in program.values())
        assert symbols['__data_end'] - symbols['__data_start'] == 2
        assert symbols['__bss_end'] - symbols['__bss_start'] == 35
        # Core-only output, not an application link: no absent renderer/kernel
        # or complete graphics are counted as fitting by this check.
        sections = subprocess.check_output([tool('avr-objdump'), '-h', str(folder / 'core.elf')], text=True)
        assert '.eeprom' not in sections
        total_old, total_new, matching, input_counts = 0, 0, 0, Counter()
        summaries = []
        for suite, frames, matches, scenarios, profile in (
                ('roster', 160, list(range(14)), ['fresh'], 'defense'),
                ('directions', 256, list(range(14)), ['fresh'], 'directions'),
                ('recovery', 512, [0, 1], ['fresh', 'exhausted', 'one-heart'], 'recovery'),
                ('pressure', 256, list(range(14)), ['fresh'], 'pressure')):
            run_folder = ROOT / f'build/native-resident-frame-{suite}-{cc}-v134'
            value = report(run_folder / 'validation.json');reports[cc, suite] = value
            assert value['resident_frame_scripts_executed'] and value['complete_frame_VM_state_and_pointer_provenance_compared']
            assert value['full_core_logic_executed'] and value['assembly_Mac_mechanics_integrated']
            assert not value['resynchronization'] and not value['invincible'] and not value['ship_eligible']
            assert not value['field469_verified'] and not value['whole_bout_pacing_verified'] and not value['full_movement_mechanics_verified']
            assert value['prior_queue_display_mirrors_verified'] and value['gameplay_mirrors_verified'] and value['core_bytes'] == 1172
            assert value['matching_updates'] == frames * len(matches) * len(scenarios)
            assert len(value['cases']) == len(matches) * len(scenarios)
            assert bool(value['recovery_required']) == (suite == 'recovery')
            assert value['seed'] == (0x46913401 if suite == 'pressure' else 0x4698601)
            for case in value['cases']:
                match, scenario = case['match'], case['scenario']
                assert match in matches and scenario in scenarios and case['profile'] == profile and case['first_difference'] is None
                assert case['requested_updates'] == case['matching_updates'] == frames
                seed = value['seed'] + match * 16 + scenarios.index(scenario)
                if suite == 'directions':inputs = direction_inputs(seed, frames)
                elif suite == 'recovery':
                    inputs = (bytes((128,)) * 3 + bytes(13) + (bytes((1,)) * 14 + bytes(4) + bytes((2,)) * 14 + bytes(4)) * ((frames + 35) // 36))[:frames]
                    inputs = inputs[:-64] + bytes(64)
                else:inputs = fuzz.inputs(profile, seed, frames)
                tag = f'm{match:02}-{scenario}-{profile}'
                assert bind(run_folder / (tag + '.inputs')) == inputs
                assert bind(run_folder / (tag + '.entry')) == bytes(fuzz.entry_for(match, scenario))
                assert json.loads(bind(run_folder / (tag + '.json'))) == case
                assert all(r['ROM'] == r['AVR'] for r in case['recent_updates'])
                if suite == 'directions':input_counts.update(inputs)
                if suite == 'recovery' and scenario != 'fresh':assert case['normal_recovery_update'] is not None
            oldstat, newstat = value['statistics']
            assert oldstat['ASM'] and newstat['ASM'] and oldstat['flash'] == oldflash and newstat['flash'] == flash
            assert oldstat['calls'] == newstat['calls'] == {'PO_TableReset': len(value['cases']), 'PO_CoreTest_Begin': len(value['cases']),
                                                          'PO_CoreTest_Frame': value['matching_updates']}
            for label in ('flash', 'resident'):
                layout = bind(run_folder / (label + '-layout.bin'))
                assert [int.from_bytes(layout[i:i + 2], 'little') for i in range(0, 8, 2)] == [951, 44, 4, 6]
            total_old += oldstat['clocks']['PO_CoreTest_Frame'];total_new += newstat['clocks']['PO_CoreTest_Frame']
            matching += value['matching_updates']
            summaries.append(dict(suite=suite, updates=value['matching_updates'],
                                  old_clocks=oldstat['clocks']['PO_CoreTest_Frame'], current_clocks=newstat['clocks']['PO_CoreTest_Frame'],
                                  old_maximum_stack=oldstat['maximum_stack_bytes'], current_maximum_stack=newstat['maximum_stack_bytes']))
        assert matching == 12480 and [input_counts[x] for x in (5, 6, 9, 10)] == [345, 373, 376, 441]
        comparisons.append(dict(compiler=cc, core_flash=flash, old_core_flash=oldflash, flash_saved=oldflash - flash,
                                core_bytes=1172, compared_physical_RAM_bytes=816, compared_mirrors=21,
                                compared_frame_VM_bytes=44, normalized_pointer_bytes=2, pointer_provenance_verified=True,
                                matching_updates=matching, old_core_clocks=total_old, current_core_clocks=total_new,
                                core_clock_increase_ratio=total_new / total_old - 1, suites=summaries))
    for suite in ('roster', 'directions', 'recovery', 'pressure'):
        assert reports['avr', suite]['cases'] == reports['gcc16', suite]['cases']
        assert reports['avr', suite]['compared_fields'] == reports['gcc16', suite]['compared_fields']
    for path in (Path(__file__), ROOT / 'tools/build_native_resident_frame_core_v134.py',
                 ROOT / 'tools/generate_native_resident_frame_scripts_v134.py', ROOT / 'tools/test_native_resident_frame_core_v134.py',
                 ROOT / 'tools/test_native_resident_frame_directions_v134.py', ROOT / 'docs/native_resident_frame_scripts_v134.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, previous_goal_turn='progress', component_only=True, goal_complete=False, ship_eligible=False,
                  production_selected=False, new_release=False, resident_frame_scripts_implemented_in_actual_core=True,
                  generic_C_sources_unchanged=True, flash_script_bytes_removed=12767, SPI_allocation_added=0,
                  existing_images_verified=42, script_bytes_checked=94215, executed_original_ROM_update_comparisons_per_compiler=12480,
                  no_mid_bout_resynchronization_or_invincibility=True, complete_frame_VM_state_and_pointer_provenance_compared=True,
                  private_stream_factory_contract=True, generic_arbitrary_flash_stream_API_replacement=False,
                  actual_kernel_SPI_executed_in_CPU_model=True, physical_ISR_preemption_verified=False,
                  full_native_frontend_integrated=False, whole_target_flash_or_SRAM_fit_verified=False,
                  all_critical_code_in_ASM=False, current_field469_and_whole_bout_verified=False,
                  full_movement_mechanics_verified=False, single_padded_UZE_dependency_requirement_preserved=True,
                  historical_document_bindings_superseded=superseded,
                  all_historical_runtime_and_test_bindings_revalidated=True,
                  comparison=comparisons, release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS resident frame core:', len(bindings), 'bindings;12480 ROM updates/compiler; whole goal INCOMPLETE', flush=True)


if __name__ == '__main__':main()
