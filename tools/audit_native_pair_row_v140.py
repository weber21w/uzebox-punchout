#!/usr/bin/env python3
"""Bind lossless semantic packets, linked expansion and its timing rejection."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from native_pair_row_v140 import encode, decode
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativePairRow_Expand'


def main():
    output = ROOT / 'build/native-pair-row-verification-v140.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        if str(path) in bindings:
            assert expected is None or bindings[str(path)] == expected, path
            return path.read_bytes()
        raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        bindings[str(path)] = h
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for name, h in value['source_bindings'].items():bind(name, h)
        return value

    previous = report(ROOT / 'build/native-pair-raster-verification-v139.json')
    corpus = report(ROOT / 'build/native-pair-row-corpus-v140.json')
    assert corpus['historical_unique_rows'] == 65710 and corpus['all_three_alignment_cases'] == 197130
    assert corpus['normal_tired_exact'] and corpus['unique_rows_with_normal_color_aliases'] == 2993
    assert corpus['maximum_packet_bytes'] == 53
    assert sum(int(n) * count for n, count in corpus['sizes'].items()) == 4968191
    assert corpus['result_sha256'] == 'a369278a358b0cb2c3819ef8dfe6ba53a2c90bbf658dd18841b80a9e5f06d752'
    assert len(corpus['profiles']) == 14 and {p['match'] for p in corpus['profiles']} == set(range(14))
    assert all(p['maximum_packet_bytes'] == (53 if p['match'] == 1 else 52) for p in corpus['profiles'])
    for phase in range(3):
        assert sum(sum(p['sizes_by_phase'][phase].values()) for p in corpus['profiles']) == 65710
        assert max(max(map(int, p['sizes_by_phase'][phase])) for p in corpus['profiles']) == 53
    expected_cases = {
        'all_bitmap_values_at_all15_positions': 3840,
        'extra_literal_rejects_without_output': 3840,
        'missing_literal_rejects_without_output': 3825,
        'all256_raw_codes_at_all120_positions': 256,
        'all_nonzero_counts_and_raw_fallback': 121,
        'all_popcounts_malformed_sparse_length': 121,
        'all_invalid_lengths': 150, 'SRAM_target_pointer_domain': 1024,
        'SRAM_packet_pointer_domain': 1024, 'overlap_and_exact_adjacency_sparse': 241,
        'overlap_and_exact_adjacency_raw': 241, 'live_stack_range_and_saved_Y_guards': 11,
        'top_SRAM_row_and_saved_Y_boundaries': 5, 'top_SRAM_packet_and_saved_Y_boundaries': 5,
        'compiled_public_header_C_ABI': 1, 'historical_maximum_and_all_alignment_samples': 686,
    }
    reports = []
    for cc, expected_flash in (('avr', 30776), ('gcc16', 31192)):
        folder = ROOT / f'build/native-pair-row-{cc}-v140';v = report(folder / 'validation.json');reports.append(v)
        assert v['compiler'] == cc and v['seed'] == 0x46914001
        assert v['total_cases'] == sum(expected_cases.values()) == 15391 and v['cases'] == expected_cases
        assert v['code_bytes'] == 302 and v['static_SRAM_bytes'] == 0 and v['internal_saved_stack_bytes'] == 2
        assert v['result_sha256'] == '9eca718f848eab679ba6916d67ae1d787c5261e0c073585f11e13a1af9431520'
        for name in ('exact_C_ABI_reads_writes_bounds_and_source_immutability',
                     'malformed_inputs_reject_before_publication', 'caller_disables_interrupts', 'joint_decoder_bytes_exact'):
            assert v[name], name
        assert v['sparse_standard_pointer_cycles'] == '1064 + literal_count'
        assert v['raw_standard_pointer_cycles'] == 594 and v['reversed_pointer_order_extra_cycles'] == 3
        assert all(v['standard_pointer_timings'][str(n)] == 1064 + n - 15 for n in range(15, 120))
        assert v['standard_pointer_timings']['120'] == 594 and v['standard_pointer_timings']['53'] == 1102
        raw = bind(folder / 'row.bin');sections = elf_sections(bind(folder / 'row.elf'))
        assert sections['.text'][1] == raw and len(raw) == 302
        assert hashlib.sha256(raw).hexdigest() == '6d8cae4fc71bb37f2d17cd8c1b2cc7f4024b700ec547541fe9c1ff0c88fc436e'
        assert all(not sections.get(name, (0, b''))[1] for name in ('.data', '.bss', '.noinit'))
        program, _ = load(folder / 'row.elf')
        assert not any(op in ('call', 'rcall', 'icall', 'out', 'sts', 'lds') for op, *_ in program.values())
        assert all(args[1] in ('0x3d', '0x3e') for op, args, *_ in program.values() if op == 'in')
        actual = map_sections(folder / 'core-plus-row.map')
        assert actual == v['public_core_plus_decoder_sections']
        assert sum(s['bytes'] for s in actual) == expected_flash == v['public_core_plus_decoder_flash'] < 61440
        joint = folder / 'core-plus-row.elf';_, names = load(joint);text = elf_sections(bind(joint))['.text']
        at = names[ENTRY] - text[0];assert text[1][at:at + len(raw)] == raw
        for symbol in ('PO_Init', 'PO_StartMatch', 'PO_SetInput', 'PO_Frame', 'PO_Input_Poll', 'PO_MacSequence_Frame'):
            assert symbol in names
        command = json.loads(bind(folder / 'joint-command.json'))
        assert '-mmcu=atmega644' in command and '-flto' in command and '-nostdlib' in command
        assert any('--relax,--gc-sections,-e,PO_Frame,' in arg for arg in command)
        assert not any(token in arg for arg in command for token in ('no-check-sections', 'allow-multiple-definition', '--defsym', '-Ttext', '--script'))
        for name in ('standalone_expand_fits156_cycle_window', 'standalone_expand_selected',
                     'full_application_fit_verified', 'new_ROM_execution', 'field469_verified',
                     'whole_bout_pacing_verified', 'ship_eligible', 'goal_complete'):
            assert not v[name], name
    assert reports[0]['historical_samples'] == reports[1]['historical_samples']
    for n in range(121):
        row = bytes([23] * n + [0] * (120 - n));packet = encode(row)
        assert decode(packet) == row and len(packet) == (15 + n if n < 105 else 120)
    assert previous['active_code_bytes'] == 214
    # These are actual stores required by full expansion, before input reads,
    # palette work, dispatch, or wrapper integration. It is already too slow.
    store_floor = 120 * 2;available = 156
    assert store_floor > available and reports[0]['standard_pointer_timings']['53'] > available
    for path in (Path(__file__), ROOT / 'src/NativePairRow.s', ROOT / 'src/NativePairRow.h',
                 ROOT / 'tools/native_pair_row_v140.py', ROOT / 'tools/test_native_pair_row_v140.py',
                 ROOT / 'tools/test_native_pair_row_corpus_v140.py', ROOT / 'docs/native_pair_row_v140.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    value = dict(passed=True, component_only=True, historical_phase_cases=197130,
                 historical_maximum_packet_bytes=53, all_dense_rows_representable_without_truncation=True,
                 normal_tired_semantics_exact=True, linked_AVR_checks_per_compiler=15391,
                 combined_linked_AVR_checks=30782, decoder_code_bytes=302,
                 post_active_available_cycles=available, full_row_store_cycle_lower_bound=store_floor,
                 actual53byte_packet_expand_cycles=1102,
                 post_active_full_expand_rejected=True, production_selected=False,
                 live_AVR_producer_verified=False, direct_compressed_raster_verified=False,
                 complete_current_graphics_verified=False, full_application_fit_verified=False,
                 new_ROM_execution=False, physical_raster_verified=False, field469_verified=False,
                 whole_bout_pacing_verified=False, perfect_full_Mac_mechanics_verified=False,
                 goal_complete=False, full_goal_complete=False, ship_eligible=False, new_release=False,
                 release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS paired row audit:', len(bindings), 'bindings;30782 linked checks;197130 historical phases', flush=True)


if __name__ == '__main__':main()
