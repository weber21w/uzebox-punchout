#!/usr/bin/env python3
"""Bind actual packed PO_Frame ASM integration without a release/timing claim."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess

from avr_tools import tool
import fuzz_fight_states as fuzz
from test_native_mac_core_avr import MIRRORS

ROOT = Path(__file__).resolve().parents[1]


def direction_inputs(seed, count):
    rng = random.Random(seed)
    stream = bytearray()
    while len(stream) < count:
        side = rng.choice((1, 2))
        vertical = rng.choice((4, 8))
        lag = rng.randrange(-4, 5)
        stream.extend(bytes(rng.randrange(2, 13)))
        if lag:
            stream.extend(bytes((side if lag < 0 else vertical,)) * abs(lag))
        stream.extend(bytes((side | vertical,)) * rng.choice((1, 2, 3, 8, 12, 24, 40)))
        stream.extend(bytes((rng.choice((side, vertical)),)) * 2)
        stream.extend(bytes((side | vertical,)) * 3)
        stream.extend(bytes(((side ^ 3) | vertical,)) * 3)
        stream.extend(bytes(8))
        if rng.randrange(3) == 0:
            stream.extend(bytes((rng.choice((64, 128, 16, 72, 136)),)) * 3)
            stream.extend(bytes(8))
    return bytes(stream[:count])


def main():
    output = ROOT / 'build/native-motion-verification-v86.json'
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
        assert value['passed'], path
        for source, digest in value['source_bindings'].items():
            bind(source, digest)
        return value

    prior = report(ROOT / 'build/native-motion-verification-v85.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    # Bind cached entrances before regeneration: a missing cache must not silently
    # turn this verification into a new entrance capture.
    for match in range(14):
        bind(ROOT / f'default/playable/entrances/{match:02}.bin')
    for name in ('capture_bout_intros', 'screen_capture', 'mini6502',
                 'extract_presentation_backgrounds', 'extract_palette_profiles',
                 'punchout_apu', 'avr_tools', 'test_native_mac_core_avr',
                 'test_native_mac_core_directions_avr', 'build_native_mac_core_avr'):
        bind(ROOT / f'tools/{name}.py')
    bind(ROOT / 'src/NativePackedMacSequenceABI.s')
    bind(ROOT / 'docs/native_mac_core_integration.md')
    bind(Path(__file__))

    expected_recovery = {
        (0, 'fresh'): ([], None),
        (0, 'exhausted'): ([dict(update=151, event='recovered', contact=3, hearts=9)], 195),
        (0, 'one-heart'): ([dict(update=13, event='exhausted'),
                          dict(update=90, event='recovered', contact=4, hearts=15)], 98),
        (1, 'fresh'): ([], None),
        (1, 'exhausted'): ([dict(update=168, event='recovered', contact=3, hearts=15)], 262),
        (1, 'one-heart'): ([dict(update=13, event='exhausted'),
                          dict(update=278, event='recovered', contact=4, hearts=15)], 298),
    }
    expected_clocks = {
        'avr': {'recovery': (23978294, 23075163), 'roster': (18212697, 17476426),
                'directions': (28017508, 26906941)},
        'gcc16': {'recovery': (23749289, 22907904), 'roster': (18001613, 17331305),
                  'directions': (27702529, 26677579)},
    }
    all_reports = {}
    comparisons = []
    seed = 0x4698601
    for cc, cflash, asmflash, stack, sequence_bytes in (
        ('avr', 43624, 43034, 123, 1604), ('gcc16', 43786, 43288, 132, 1606),
    ):
        builds = []
        for asm, flash in ((False, cflash), (True, asmflash)):
            folder = ROOT / f'build/native-mac-core-{"asm" if asm else "C"}-{cc}-v86'
            build = report(folder / 'validation.json')
            builds.append(build)
            assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
            assert build['assembly_Mac_mechanics'] == asm and build['packed_bytes'] == 816
            assert build['flash_bytes'] == flash and build['original_core_scheduling_compiled']
            assert not build['full_native_video']
            flags = set(build['C_flags'])
            assert {'-mmcu=atmega644', '-DF_CPU=28636360UL', '-Os', '-flto',
                    '-fsigned-char', '-ffreestanding', '-fno-inline-small-functions',
                    '-fomit-frame-pointer', '-mcall-prologues', '-DPO_DIAGNOSTICS=0',
                    '-DPO_ATLAS_RENDERER=1', '-DPO_COMPLETE_ROSTER=1',
                    '-DPO_ROM_MAC_MOTION=1', '-DPO_ROM_OPP_PATTERN=1',
                    '-DPO_MAC_SEQUENCE_TRACE=0', '-DPO_MAC_SEQUENCE_SPI=1',
                    '-DPO_SHARED_SCENE_READ=1', '-DPO_NATIVE_VIDEO=0'} <= flags
            elf = folder / 'core.elf'
            binary = bind(folder / 'core.bin')
            bind(elf)
            sections = {}
            for line in subprocess.check_output([tool('avr-size'), '-A', str(elf)], text=True).splitlines():
                row = line.split()
                if len(row) == 3 and row[0].startswith('.'):
                    sections[row[0]] = int(row[1])
            assert sections['.text'] + sections['.data'] == flash == len(binary)
            assert sections['.data'] == 2 and sections['.bss'] == 35
            assert sections.get('.eeprom', 0) == 0
            if asm:
                symbols = {}
                for line in subprocess.check_output([tool('avr-nm'), '-S', str(elf)], text=True).splitlines():
                    row = line.split()
                    if len(row) == 4:
                        symbols[row[-1]] = (int(row[0], 16), int(row[1], 16))
                aliases = (('PO_Input_Poll', 'PO_NativeMacPackedInput_Poll', 256),
                           ('PO_Input_SelectFight', 'PO_NativeMacPackedInput_SelectFight', 342),
                           ('PO_MacSequence_Frame', 'PO_NativePackedMacSequence_Frame', sequence_bytes))
                for alias, native, size in aliases:
                    assert symbols[alias] == symbols[native] and symbols[alias][1] == size
                disassembly = subprocess.check_output([tool('avr-objdump'), '-d', str(elf)], text=True)
                for name in ('PO_Input_Poll', 'PO_MacSequence_Frame'):
                    assert re.search(r'\b(?:r?call)\s+[^\n]*<' + name + r'>', disassembly), name
                # No packed C object is linked alongside its ASM replacement.
                source_paths = [Path(path).name for path in build['source_bindings']]
                assert 'PunchOutInput.c' not in source_paths and 'PunchOutMacSequence.c' not in source_paths

        total_c = total_asm = matching = 0
        for suite, profile, frames, matches, scenarios in (
            ('recovery', 'recovery', 512, range(2), ('fresh', 'exhausted', 'one-heart')),
            ('roster', 'defense', 160, range(14), ('fresh',)),
            ('directions', 'directions', 256, range(14), ('fresh',)),
        ):
            folder = ROOT / f'build/native-mac-core-{suite}-{cc}-v86'
            value = report(folder / 'validation.json')
            all_reports[cc, suite] = value
            assert value['component_only'] and value['full_core_logic_executed']
            assert value['assembly_Mac_mechanics_integrated']
            assert not value['resynchronization'] and not value['invincible']
            assert not value['full_native_frontend'] and not value['ship_eligible']
            assert not value['field469_verified'] and not value['whole_bout_pacing_verified']
            assert not value['full_movement_mechanics_verified']
            assert value['seed'] == seed and value['core_bytes'] == 1172
            assert len(MIRRORS) == 21 and len(value['compared_fields']) == 38
            assert value['prior_queue_display_mirrors_verified'] and value['gameplay_mirrors_verified']
            assert value['recovery_required'] == (suite == 'recovery')
            assert [(c['match'], c['scenario']) for c in value['cases']] == [
                (match, scenario) for match in matches for scenario in scenarios]
            counts = Counter()
            for case in value['cases']:
                match, scenario = case['match'], case['scenario']
                assert case['profile'] == profile and case['first_difference'] is None
                assert case['requested_updates'] == case['matching_updates'] == frames
                tag = f'm{match:02}-{scenario}-{profile}'
                entry = bind(folder / (tag + '.entry'))
                assert entry == fuzz.entry_for(match, scenario)
                inputs = bind(folder / (tag + '.inputs'))
                case_seed = seed + match * 16 + scenarios.index(scenario)
                if suite == 'recovery':
                    buttons = (bytes((128,)) * 3 + bytes(13) +
                               (bytes((1,)) * 14 + bytes(4) + bytes((2,)) * 14 + bytes(4)) *
                               ((frames + 35) // 36))[:frames]
                    buttons = buttons[:-64] + bytes(64)
                    events, normal = expected_recovery[match, scenario]
                    assert case['events'] == events and case['normal_recovery_update'] == normal
                elif suite == 'directions':
                    buttons = direction_inputs(case_seed, frames)
                else:
                    buttons = fuzz.inputs(profile, case_seed, frames)
                assert inputs == buttons
                counts.update(inputs)
                assert json.loads(bind(folder / (tag + '.json'))) == case
                assert all(row['ROM'] == row['AVR'] for row in case['recent_updates'])
            if suite == 'directions':
                assert [counts[x] for x in (5, 6, 9, 10)] == [345, 373, 376, 441]
                assert all(counts[x] for x in (1, 2, 4, 8))
            updates = frames * len(matches) * len(scenarios)
            assert value['matching_updates'] == updates
            c, asm = value['statistics']
            assert not c['ASM'] and asm['ASM']
            assert (c['clocks']['PO_CoreTest_Frame'], asm['clocks']['PO_CoreTest_Frame']) == expected_clocks[cc][suite]
            for stat, build in zip((c, asm), builds):
                assert stat['compiler'] == build['compiler'] and stat['flash'] == build['flash_bytes']
                assert stat['calls'] == {'PO_TableReset': len(value['cases']),
                    'PO_CoreTest_Begin': len(value['cases']), 'PO_CoreTest_Frame': updates}
                assert stat['maximum_stack_bytes'] == stack
            total_c += c['clocks']['PO_CoreTest_Frame']
            total_asm += asm['clocks']['PO_CoreTest_Frame']
            matching += updates
        assert matching == 8896
        comparisons.append(dict(compiler=cc,matching_updates=matching,
            C_frame_clocks=total_c,ASM_frame_clocks=total_asm,
            frame_clock_reduction=1-total_asm/total_c,C_flash=cflash,ASM_flash=asmflash,
            flash_saved=cflash-asmflash,maximum_observed_core_stack=stack))

    for suite in ('recovery', 'roster', 'directions'):
        a, b = (all_reports[cc, suite] for cc in ('avr', 'gcc16'))
        assert a['cases'] == b['cases'] and a['compared_fields'] == b['compared_fields']
    bind(ROOT / 'dist/128k/PUNCHOUT.UZE', prior['release_sha256'])
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True,all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False,all_timing_gates_passed=False,goal_complete=False,
        ship_eligible=False,new_release=False,previous_checkpoint='native-motion-verification-v85.json',
        previous_goal_turn='progress',current_goal_turn='progress',release_sha256=prior['release_sha256'],
        capacity=131072,minimum_free_bytes=20791,Sandman_free_bytes=30758,
        actual_packed_PO_Frame_ASM_integration_verified=True,
        linked_core_updates_per_compiler=8896,linked_core_updates_both_compilers=17792,
        C_ASM_physical_RAM_bytes_compared=816,C_ASM_scalar_mirrors_compared=21,
        ROM_field_groups_compared=38,ROM_display_mirrors_compared=5,ROM_gameplay_projections_compared=7,
        selected_in_bout_exhaustion_and_neutral_recovery_verified=True,
        cached_entrance_entries_used=True,new_physical_entrance_execution=False,
        full_movement_mechanics_verified=False,full_native_frontend_integrated=False,
        all_performance_critical_elements_in_assembly=False,full_target_flash_fit_verified=False,
        full_target_SRAM_and_stack_verified=False,physical_IRQ_SPI_admission_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,
        whole_game_preparation_deadline_verified=False,whole_game_content_and_state_coverage_verified=False,
        full_ISR_and_upper_screen_verified=False,comparisons=comparisons,
        packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('VERIFIED v86:', len(bindings), 'bindings; actual PO_Frame/ASM/ROM/recovery gates PASS; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
