#!/usr/bin/env python3
"""Bind exact-output native batching and its measured traffic/timing limits."""
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from generate_native_batched_plan import generate, choices

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-motion-verification-v90.json'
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
        for filename, digest in value['source_bindings'].items():
            bind(filename, digest)
        return value

    def identity(case):
        return {k: case[k] for k in ('match', 'tired', 'snapshot_file', 'snapshot',
                'warm', 'buffer', 'wide', 'capacity', 'command_sha256', 'semantic_sha256', 'field')}

    def check_case(case):
        assert sum(case['instruction_profile'].values()) == case['prepare_clocks']
        assert sum(case[k] for k in ('entry_clocks', 'foreground_clocks', 'begin_clocks',
                                     'stage_clocks', 'consume_clocks')) == case['prepare_clocks']
        assert case['foreground_table_writes'] == (0 if case['warm'] else 683)
        assert case['prepare_clocks'] > 124440

    prior = report(ROOT / 'build/native-motion-verification-v89.json')
    assert not prior['goal_complete'] and not prior['ship_eligible']
    assert bind(ROOT / 'src/NativeFightPlanBatched.c').decode() == generate()
    for name in ('generate_native_batched_plan.py', 'build_native_batched_prepare_avr.py',
                 'test_native_batched_capacities.py'):
        bind(ROOT / 'tools' / name)
    bind(Path(__file__))
    bind(ROOT / 'docs/native_batched_foreground.md')
    values = {}
    comparisons = []
    for cc, flash, extent, stack, refstack, guardstack, coldclocks, warmclocks in (
        ('avr', 63966, 65480, 206, 283, 32, 1357219, 709969),
        ('gcc16', 63732, 65096, 211, 299, 28, 1309846, 698755),
    ):
        folder = ROOT / f'build/native-batched-prepare-{cc}-v90'
        build = report(folder / 'validation.json')
        assert build['build_only'] and not build['runtime_verified'] and not build['ship_eligible']
        elf = folder / 'rows.elf'
        bind(elf)
        binary = bind(folder / 'rows.bin')
        assert len(binary) == extent <= 65536
        oldbinary = bind(ROOT / f'build/native-fight-prepare-{cc}-v89/rows.bin')
        sections = {}
        for line in subprocess.check_output([tool('avr-size'), '-A', str(elf)], text=True).splitlines():
            row = line.split()
            if len(row) == 3 and row[0].startswith('.'):
                sections[row[0]] = (int(row[1]), int(row[2]))
        assert sum(n for name, (n, at) in sections.items()
                   if name in ('.text', '.data') or name.startswith('.native_')) == flash
        assert sections['.data'][0] == 2 and sections['.bss'][0] == 35
        assert not sections.get('.eeprom', (0, 0))[0]
        assert '.native_plan_reference' not in sections
        code = sorted((at, at+n, name) for name, (n, at) in sections.items()
                      if name == '.text' or name.startswith('.native_'))
        assert all(a[1] <= b[0] for a, b in zip(code, code[1:])), code
        for name, (n, at) in sections.items():
            if name.startswith('.native_') and not name.startswith('.native_fg_'):
                assert binary[at:at+n] == oldbinary[at:at+n], name
        symbols = subprocess.check_output([tool('avr-nm'), str(elf)], text=True)
        assert 'PO_NativeFightPrepare_Run' in symbols and 'PO_NativeForegroundRows_Fill' in symbols
        assert 'PO_NativeDirectCommands_PushReference' not in symbols
        assert 'PO_NativeDirectCommands_Publish' not in symbols
        assert all(line.split()[-1] in ('__eeprom_end', '__EEPROM_REGION_LENGTH__')
                   for line in symbols.splitlines() if 'eeprom' in line.lower())
        for suite, fields, rows, expected_stack, faults in (
            ('roster', 56, 8064, stack, 12), ('referee', 8, 1152, refstack, 12),
            ('bus', 2, 288, stack, 12), ('guards', 2, 288, stack, 18),
        ):
            value = report(ROOT / f'build/native-batched-{suite}-{cc}-v90/validation.json')
            values[cc, suite] = value
            old = report(ROOT / f'build/native-fight-prepare-{suite}-{cc}-v89/validation.json')
            assert value['fields'] == fields and value['matching_rows'] == rows
            assert value['maximum_stack_bytes'] == expected_stack
            assert len(value['transfer_faults']) == faults
            for key in ('complete_command_and_cache_SPI_equals_C_reference',
                        'real_staging_and_compact_consume', 'same_epoch_restage_verified',
                        'native_foreground_Fill_executed', 'native_exact_input_foreground_cache_hits',
                        'complete_preparation_instruction_profile'):
                assert value[key], (suite, key)
            for key in ('foreground_table_supplied_by_oracle', 'native_frontend_integrated',
                        'field469_verified', 'whole_bout_pacing_verified',
                        'full_preparation_deadline_verified', 'ship_eligible'):
                assert not value[key], (suite, key)
            assert list(map(identity, value['fields_tested'])) == list(map(identity, old['fields_tested']))
            for case in value['fields_tested']:
                check_case(case)
                for key, suffix in (('command_sha256', '.commands'), ('semantic_sha256', '.rows')):
                    assert any(path.endswith(suffix) and digest == case[key]
                               for path, digest in value['source_bindings'].items())
        roster = values[cc, 'roster']
        assert {c['match'] for c in roster['fields_tested']} == set(range(14))
        assert {c['tired'] for c in roster['fields_tested']} == {0, 1}
        bus = values[cc, 'bus']['fields_tested']
        assert [c['prepare_clocks'] for c in bus] == [coldclocks, warmclocks]
        for c, expected in zip(bus, (dict(transfers=17210, read_commands=793, write_commands=286,
                payload_reads=6471, payload_writes=6423, serial_hardware_floor_clocks=275360),
                dict(transfers=7482, read_commands=276, write_commands=38,
                payload_reads=3410, payload_writes=2816, serial_hardware_floor_clocks=119712))):
            assert c['SPI_traffic'] == expected
        capacities = report(ROOT / f'build/native-batched-capacities-{cc}-v90/validation.json')
        values[cc, 'capacities'] = capacities
        assert capacities['capacities'] == list(range(10, 251, 10))
        assert capacities['fields'] == 50 and capacities['matching_rows'] == 7200
        assert capacities['transfer_failures'] == 300 and capacities['configured_batch_tail_canaries']
        assert capacities['native_foreground_Fill_executed']
        for item in capacities['cases']:
            capacity = item['capacity']
            packed = choices(capacity)
            rows, log = packed >> 3, packed & 7
            reserved = 0 if log == 7 else (1 << log)*3
            assert rows >= 1 and rows*9+reserved <= capacity
            input_commands = 144 if log == 7 else (144+(1 << log)-1)//(1 << log)
            output_commands = (144+rows-1)//rows
            command_writes = (1520+capacity-1)//capacity
            assert item['maximum_stack_bytes'] == stack
            for case, canonical in zip(item['fields_tested'], bus):
                check_case(case)
                assert case['command_sha256'] == canonical['command_sha256']
                assert case['semantic_sha256'] == canonical['semantic_sha256']
                traffic = case['SPI_traffic']
                assert traffic['read_commands'] == (258 if case['warm'] else 775)+input_commands
                assert traffic['write_commands'] == (0 if case['warm'] else 248)+output_commands+command_writes
                assert traffic['payload_reads'] == (3410 if case['warm'] else 6471)
                assert traffic['payload_writes'] == (2816 if case['warm'] else 6423)
                assert traffic['transfers'] == traffic['payload_reads']+traffic['payload_writes']+4*(
                    traffic['read_commands']+traffic['write_commands'])
                assert traffic['serial_hardware_floor_clocks'] == 16*traffic['transfers']
        unit = report(ROOT / f'build/native-batched-packet-guard-{cc}-v90/validation.json')
        assert (unit['cases'], unit['accepted'], unit['rejected']) == (6504, 2420, 4084)
        assert unit['maximum_stack_bytes'] == guardstack and unit['seed'] == 0x4698901
        assert unit['all_five_segment_counts_executed'] and unit['all_physical_segments_checked_for_overlap']
        assert unit['independent_header_range_overlap_oracle'] and unit['ABI_input_and_stack_guards']
        assert unit['result_sha256'] == 'b12081b933afc5f80c81bd7d8936e47da598119c1e98e9a6005811dbcda899cd'
        comparisons.append(dict(compiler=cc, loaded_section_bytes=flash, binary_extent=extent,
            roster_stack=stack, referee_stack=refstack, Sandman_cold_clocks=coldclocks,
            Sandman_warm_clocks=warmclocks))
    for suite in ('roster', 'referee', 'bus', 'guards'):
        assert list(map(identity, values['avr', suite]['fields_tested'])) == list(map(identity, values['gcc16', suite]['fields_tested']))
        assert values['avr', suite]['transfer_faults'] == values['gcc16', suite]['transfer_faults']
    for a, b in zip(values['avr', 'capacities']['cases'], values['gcc16', 'capacities']['cases']):
        assert a['capacity'] == b['capacity']
        assert list(map(identity, a['fields_tested'])) == list(map(identity, b['fields_tested']))
        assert [c['SPI_traffic'] for c in a['fields_tested']] == [c['SPI_traffic'] for c in b['fields_tested']]
    bind(ROOT / 'dist/128k/PUNCHOUT.UZE', prior['release_sha256'])
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    result = dict(passed=True, all_selected_functional_component_tests_passed=True,
        all_component_tests_passed=False, all_timing_gates_passed=False,
        goal_complete=False, ship_eligible=False, new_release=False,
        previous_checkpoint='native-motion-verification-v89.json',
        previous_goal_turn='progress', current_goal_turn='progress',
        release_sha256=prior['release_sha256'], capacity=131072,
        minimum_free_bytes=20791, Sandman_free_bytes=30758,
        native_foreground_through_command_preparation_executed=True,
        complete_command_and_cache_SPI_equals_C_reference=True,
        all_25_capacities_executed=True, actual_bus_counts_checked_at_every_capacity=True,
        full_preparations_per_compiler=64, full_preparation_rows_per_compiler=9216,
        capacity_preparations_per_compiler=50, capacity_rows_per_compiler=7200,
        extra_bus_and_guard_replay_preparations_per_compiler=4,
        preparation_failures_per_compiler=354, packet_guard_cases_per_compiler=6504,
        warm_SPI_transfers=7482, warm_SPI_hardware_floor=119712,
        cold_SPI_transfers=17210, cold_SPI_hardware_floor=275360,
        SPI_transfers_saved_per_preparation=480, SPI_floor_clocks_saved=7680,
        warm_SPI_floor_below_optimistic_124440_window=True,
        cold_SPI_floor_exceeds_optimistic_124440_window=True,
        new_static_buffers=0, new_SPI_allocation_bytes=0, plan_state_bytes=13,
        caller_owned_job_state_bytes=21, layout_table_flash_bytes=25,
        full_native_frontend_integrated=False, all_performance_critical_elements_in_assembly=False,
        full_target_flash_fit_verified=False, full_target_SRAM_and_stack_verified=False,
        physical_IRQ_SPI_admission_verified=False, field469_handoff_verified=False,
        whole_bout_pacing_verified=False, whole_game_preparation_deadline_verified=False,
        whole_game_content_and_state_coverage_verified=False, full_ISR_and_upper_screen_verified=False,
        new_executed_ROM_gameplay_or_raster_pixel_proof=False,
        comparisons=comparisons, packaging_requirement=prior['packaging_requirement'], source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2)+'\n')
    print('VERIFIED v90:', len(bindings), 'bindings; exact-output batching PASS; full deadline NOT met; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
