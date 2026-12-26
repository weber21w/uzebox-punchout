#!/usr/bin/env python3
"""Bind the actual SPI handoff reader and combined native core checkpoint."""
import hashlib
import json
from pathlib import Path
import struct

from fuzz_fight_states import source_digest

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v51.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n')
    bindings = {}

    def bind(path, digest=None):
        if not path.is_absolute():
            path = ROOT/path
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or digest == actual, ('Stale binding', str(path))
        assert bindings.get(str(path.resolve()), actual) == actual
        bindings[str(path.resolve())] = actual
        return raw

    def report(name, archived_core_tool=False):
        value = json.loads(bind(ROOT/'build'/name/'validation.json'))
        assert value['passed'], name
        for path, digest in value.get('source_bindings', {}).items():
            path = Path(path)
            if archived_core_tool and path == ROOT/'tools/test_native_video_core.py':
                # Only the test orchestration changed. Preserve the exact
                # historical tool that actually produced these old results;
                # revalidate every tested C/header/harness/binary unchanged.
                bind(ROOT/'build/native-video-core-baseline-v50/test_native_video_core.py', digest)
            else:
                bind(path, digest)
        return value

    allocated = report('native-video-seed-allocated-v51')
    tests = [report(name) for name in ('native-video-seed-avr-v51', 'native-video-seed-gcc16-v51')]
    core = [report(name) for name in ('native-video-seed-core-v51',
        'native-video-seed-core-exhausted-v51', 'native-video-seed-core-getup-v51')]
    assert allocated['extension'] == 'NV51' and allocated['minimum_free_bytes'] == 251
    assert len(allocated['cases']) == 14 and allocated['seed_bytes_per_profile'] == 292
    for case in allocated['cases']:
        match = case['match']
        folder = ROOT/'build/native-video-seed-allocated-v51'
        layout = json.loads(bind(folder/f'fight-{match:02}.json'))
        image = bind(folder/f'fight-{match:02}.bin', layout['sha256'])
        assert len(image) == 131072 and image[32768:32772] == b'PN45'
        directory = layout['native_video_seed']['directory']
        assert image[directory:directory+4] == b'NV51'
        size, count, stored_match = struct.unpack_from('<HBB', image, directory+4)
        assert size == 292 and 1 <= count <= 4 and stored_match == match
    assert [r['AVR_calls'] for r in tests] == [1161, 1162]
    assert [r['maximum_component_stack_bytes'] for r in tests] == [138, 133]
    assert [r['linked_test_text_bytes'] for r in tests] == [1510, 1518]
    for value in tests:
        assert value['host_calls'] == 331 and value['host_epoch_faults'] == 44
        assert value['profiles'] == 14 and value['physical_RAM_bytes_tested'] == [816, 2048]
        assert value['malformed_images'] == 23 and value['valid_synthetic_fragmentations'] == 37
        assert value['AVR_receive_faults'] == 327
        assert value['all_failures_preserve_all_RAM'] and value['real_kernel_SPI']
        assert value['completed_transfer_SPI_model'] and value['physical_AVR_stack']
        assert value['new_static_SRAM_bytes'] == 0 and value['minimum_SPI_read_gap'] >= 16
    assert [r['matching_updates'] for r in core] == [14336, 1536, 1536]
    assert [len(r['cases']) for r in core] == [28, 3, 2]
    assert {case['match'] for case in core[0]['cases']} == set(range(14))
    for value in core:
        assert value['real_seed_reader_integrated'] and value['host_core_integration']
        assert value['original_ROM_executed'] and not value['invincible']
        assert not value['mid_bout_resynchronization']
        assert value['working_and_display_OAM_compared'] and value['Mac_shadow_bytes_per_update'] == 211
        for case in value['cases']:
            assert case['first_difference'] is None and case['matching_updates'] == case['requested_updates']

    old = [report(name, archived_core_tool=True) for name in
        ('native-video-core-final-v50', 'native-video-core-final-exhausted-v50', 'native-video-core-getup-v50')]
    assert sum(value['matching_updates'] for value in old) == 30208
    # The standalone working-OAM AVR/SPI source and data are also unchanged.
    oam = [report(name) for name in ('native-oam-access-packed-avr-v49',
        'native-oam-access-packed-gcc16-v49')]
    assert all(value['packed_RAM_verified'] and value['fixture_calls'] == 3103 for value in oam)
    missing = report('native-oam-data-selectors-v49')
    assert missing['cases'][11]['missing_full_page_bytes'] == 3072
    release = 'd3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea'
    bind(ROOT/'dist/128k/PUNCHOUT.UZE', release)
    bind(ROOT/'default/PUNCHOUT.UZE', 'fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1')
    bind(ROOT/'docs/native_video_seed.md')
    bind(Path(__file__))
    result = dict(passed=True, goal_complete=False, ship_eligible=False, new_release=False,
        release_sha256=release, current_source_sha256=source_digest(),
        seed_reader=dict(format='NV51/VH50', seed_bytes=292, profiles=14,
            real_production_adapter=True, real_kernel_SPI=True,
            physical_RAM_bytes_tested=[816, 2048], new_static_SRAM_bytes=0,
            maximum_component_stack_bytes=[r['maximum_component_stack_bytes'] for r in tests],
            maximum_call_clocks=[r['maximum_call_clocks'] for r in tests],
            all_failure_RAM_unchanged=True, failed_OAM_may_be_partial=True),
        current_host_core=dict(real_seed_reader=True, exact_updates=17408,
            working_and_display_OAM_exact=True, Mac_PPU_shadow_bytes=211,
            backend_is_host_physical_image_copy=True, other_reads_use_full_ROM=True),
        unchanged_v50_core=dict(exact_updates=30208, original_test_tool_archived=True,
            tested_gameplay_sources_harness_and_executables_unchanged=True),
        component_images=dict(image_ABI='PN45', extension='NV51', images=14,
            bytes_per_image=131072, minimum_free_bytes=251, production_selected=False),
        observed_Sandman_gap_bytes=2821, complete_OAM_metadata_allocated=False,
        full_AVR_core_frontend_integrated=False, final_frontend_ownership_verified=False,
        full_native_foreground_verified=False, field469_handoff_verified=False,
        whole_bout_pacing_verified=False, main_and_IRQ_stack_verified=False,
        unconditional_full_body_rebuild_rejected=True,
        packaging_requirement='One padded .uze with packrom dependency= embedded assets; no EEPROM or runtime sidecars',
        source_bindings=bindings)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    output.write_text(json.dumps(result, indent=2)+'\n')
    print('PASS v51:', len(bindings), 'bindings; 17408 core updates using the actual seed reader; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
