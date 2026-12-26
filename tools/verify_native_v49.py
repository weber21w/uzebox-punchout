#!/usr/bin/env python3
"""Bind the native working-OAM checkpoint without declaring a playable build."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v49.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n')
    bindings = {}

    def bind(path, digest=None):
        if not path.is_absolute():
            path = ROOT/path
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or actual == digest, ('Stale binding', str(path))
        assert bindings.get(str(path.resolve()), actual) == actual
        bindings[str(path.resolve())] = actual
        return raw

    def report(name):
        path = ROOT/'build'/name
        if path.is_dir():
            path /= 'validation.json'
        value = json.loads(bind(path))
        assert value['passed'], name
        for path, digest in value.get('source_bindings', {}).items():
            bind(Path(path), digest)
        return value

    host = [report('native-oam-access-host-v49'),
            report('native-oam-access-packed-host-v49')]
    avr = [report('native-oam-access-packed-avr-v49'),
           report('native-oam-access-packed-gcc16-v49')]
    selectors = report('native-oam-selectors-v49')
    extended = report('native-oam-selectors-packed-gcc16-v49')
    data = report('native-oam-data-selectors-v49')
    assert all(r['native_C890_calls'] == 14587 and r['completed_fight_updates'] == 14336
               and r['ROM_data_reads'] == 144815 and r['fixtures'] == 3103 for r in host)
    assert all(r['persistent_native_RAM_and_OAM'] and not r['mid_bout_resynchronization']
               and r['other_ROM_stages_relay_individual_writes'] for r in host)
    assert not host[0]['packed_RAM'] and host[1]['packed_RAM']
    assert all(r['packed_RAM_verified'] and r['physical_RAM_bytes'] == 816 and
               r['fixture_calls'] == 3103 and r['all14_profiles_verified'] and
               r['physical_AVR_stack'] and r['original_kernel_SPI'] and
               r['completed_transfer_SPI_model'] and r['minimum_SPI_read_gap'] >= 16
               for r in avr)
    assert selectors['calls_per_layout'] == 12072 and selectors['fixtures'] == 3819
    assert len(selectors['absolute_OAM_crossings']) == 25
    assert len(selectors['excluded_non_ROM_record_slots']) == 2
    assert len(selectors['rejected_unretained_data_cases']) == 177
    assert len(selectors['ROM_instruction_limit_cases']) == 7
    assert extended['fixture_calls'] == selectors['fixtures']
    assert {s['match'] for s in extended['samples']} == set(range(14)) | {19}
    assert extended['packed_RAM_verified'] and extended['physical_AVR_stack']
    assert extended['original_kernel_SPI'] and extended['minimum_SPI_read_gap'] >= 16
    assert data['ROM_data_reads'] == 284879 and not data['new_data_allocated']
    assert data['cases'][11]['missing_full_page_bytes'] == 3072
    assert data['cases'][11]['current_free_bytes'] == 543

    translation = json.loads(bind(ROOT/'build/native-oam-reproduced-v49/translation.json'))
    for path, digest in translation['source_bindings'].items():
        bind(Path(path), digest)
    assert translation['generated'] and translation['reachable_instructions'] == 2156
    assert len(translation['proven_repeats']) == 19
    generated = bind(ROOT/'build/native-oam-reproduced-v49/PunchOutNativeOAM.inc',
                     translation['output_sha256'])
    assert bind(ROOT/'src/PunchOutNativeOAM.inc') == generated

    # Revalidate the previous evidence rather than pretending that its broad
    # source digest already includes an unlinked new component. The harness
    # explicitly excludes Native*.c except its fixed list of seven modules.
    previous = report('native-motion-verification-v48.json')
    old_files = sorted(p for p in (ROOT/'src').glob('PunchOut*')
                       if p.suffix in ('.c', '.h', '.inc') and
                       not p.name.startswith('PunchOutNativeOAM'))
    old_digest = hashlib.sha256(b''.join(bind(p) for p in old_files)).hexdigest()
    assert old_digest == previous['current_source_sha256']
    for name in ('mac-motion-final-v48', 'mac-motion-final-fresh-v48'):
        movement = report(name)
        assert movement['source_sha256'] == old_digest
        folder = ROOT/'build'/name
        harness = bind(folder/'replay.c') + bind(folder/'Core.c')
        assert hashlib.sha256(harness).hexdigest() == movement['build']['harness_sha256']
    # All requirements outside this component remain explicit limitations.
    for match in range(14):
        folder = ROOT/'build/native-row-linear-allocated-v45'
        layout = json.loads(bind(folder/f'fight-{match:02}.json'))
        image = bind(folder/f'fight-{match:02}.bin', layout['sha256'])
        assert len(image) == 131072 and layout['image_ABI'] == 'PN45'
    release = 'd3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea'
    bind(ROOT/'dist/128k/PUNCHOUT.UZE', release)
    bind(ROOT/'docs/native_oam_producer.md')
    bind(Path(__file__))
    result = dict(passed=True, goal_complete=False, runtime_integrated=False,
        ship_eligible=False, new_release=False, release_sha256=release,
        working_OAM=dict(native_C=True, reachable_ROM_instructions=2156,
            proven_native_repeat_folds=19, persistent_calls_per_RAM_layout=14587,
            persistent_fight_updates_per_RAM_layout=14336,
            selector_calls_per_RAM_layout=12072, absolute_OAM_cross_page_cases=25,
            physical_RAM_bytes=816, caller_OAM_bytes=256, new_static_SRAM_bytes=0,
            AVR_persistent_fixtures_per_compiler=3103,
            AVR_extended_selector_fixtures=3819,
            persistent_AVR_maximum_clocks=[v['maximum_clocks'] for v in avr],
            selector_AVR_maximum_clocks=extended['maximum_clocks']),
        selector_catalogue=dict(null_record_slots=2, unretained_data_cases=177,
            ROM_instruction_limit_cases=7, these_cases_are_not_fidelity_passes=True),
        observed_resident_gap=dict(Sandman_missing_page_bytes=3072,
            Sandman_free_bytes=543, Joe_missing_page_bytes=2560, Joe_free_bytes=2328,
            new_data_allocated=False, exhaustive_table_coverage_proved=False),
        movement_evidence=dict(previous_checkpoint='v48',
            tested_source_bytes_unchanged=True, newly_unlinked_module='PunchOutNativeOAM',
            compared_updates=previous['fresh_ROM_fuzz']['matching_updates'],
            fresh_run_this_checkpoint=False),
        selected_data='PN45/NR45, 14 x 131072 bytes, minimum 543 bytes free',
        working_OAM_integrated_with_core=False, visible_DMA_state_verified=False,
        full_native_foreground_verified=False, field469_handoff_verified=False,
        whole_bout_pacing_verified=False, main_and_IRQ_stack_verified=False,
        unconditional_full_body_rebuild_rejected=True,
        packaging_requirement='One padded .uze with packrom dependency= embedded assets; no EEPROM or runtime sidecars',
        source_bindings=bindings)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    output.write_text(json.dumps(result, indent=2)+'\n')
    print('PASS v49:', len(bindings), 'bindings; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
