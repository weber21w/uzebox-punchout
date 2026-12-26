#!/usr/bin/env python3
"""Verify native core/display-state integration without declaring a release."""
import hashlib
import json
from pathlib import Path
import struct

from fuzz_fight_states import source_digest
from probe_native_mac_packed import references

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v50.json'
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
        for source, digest in value.get('source_bindings', {}).items():
            bind(Path(source), digest)
        return value

    audit = report('native-video-handoff-v50')
    core = [report(name) for name in ('native-video-core-final-v50',
        'native-video-core-final-exhausted-v50', 'native-video-core-getup-v50')]
    seed = report('native-video-seed-allocated-v50')
    assert len(audit['fields']) == 14336 and len(audit['cases']) == 28
    always = ('early_working_equals_visible', 'visible_unchanged_after_early',
        'PPU_unchanged_after_early', 'palette_unchanged_after_early',
        'hardware_banks_unchanged_after_early', 'hardware_control_unchanged_after_early',
        'prior_low_shadow_matches_display', 'final_high_shadow_matches_display',
        'prior_scroll_matches_early')
    assert all(field[key] for field in audit['fields'] for key in always)
    unsafe = sum(not field['first_C890_working_equals_visible'] for field in audit['fields'])
    height = sum(not field['final_height_shadow_matches_display'] for field in audit['fields'])
    assert unsafe == 41 and height == 122
    assert [r['matching_updates'] for r in core] == [14336, 14336, 1536]
    assert [len(r['cases']) for r in core] == [28, 28, 2]
    for result in core:
        assert result['host_core_integration'] and result['original_ROM_executed']
        assert not result['invincible'] and not result['mid_bout_resynchronization']
        assert result['working_and_display_OAM_compared'] and result['Mac_shadow_bytes_per_update'] == 211
        for case in result['cases']:
            assert case['first_difference'] is None and case['matching_updates'] == case['requested_updates']
    for result in core[:2]:
        assert {case['match'] for case in result['cases']} == set(range(14))
    assert seed['image_ABI'] == 'PN45' and seed['extension'] == 'NV50'
    assert seed['seed_bytes_per_profile'] == 292 and seed['minimum_free_bytes'] == 251
    for match in range(14):
        folder = ROOT/'build/native-video-seed-allocated-v50'
        layout = json.loads(bind(folder/f'fight-{match:02}.json'))
        image = bind(folder/f'fight-{match:02}.bin', layout['sha256'])
        assert len(image) == 131072 and image[32768:32772] == b'PN45'
        directory = layout['native_video_seed']['directory']
        assert image[directory:directory+4] == b'NV50'
        size, count = struct.unpack_from('<HB', image, directory+4)
        raw = bytearray()
        for i in range(count):
            at = directory+7+i*5
            address = int.from_bytes(image[at:at+3], 'little')
            length = struct.unpack_from('<H', image, at+3)[0]
            raw += image[address:address+length]
        assert size == len(raw) == 292 and raw[:4] == b'VH50'

    # The C890 producer and its actual packed-RAM AVR/SPI tests did not change.
    oam_avr = [report(name) for name in ('native-oam-access-packed-avr-v49',
        'native-oam-access-packed-gcc16-v49', 'native-oam-selectors-packed-gcc16-v49')]
    assert [r['fixture_calls'] for r in oam_avr] == [3103, 3103, 3819]
    assert all(r['packed_RAM_verified'] and r['physical_RAM_bytes'] == 816 and
               r['original_kernel_SPI'] and r['physical_AVR_stack'] for r in oam_avr)
    missing = report('native-oam-data-selectors-v49')
    assert missing['cases'][11]['missing_full_page_bytes'] == 3072
    # Prior exact pixel/SPI evidence is still scoped to the unchanged raster,
    # not upgraded to proof that the new core is connected to it.
    raster = report('native-palette-shared-pipeline-v48')
    assert raster['full_body_SPI_data_write_floor_clocks'] == 195840

    # Default packed star stores: isolated LTO sizes using the target flags.
    bench = ROOT/'build/native-video-star-default-packed-v50'
    sizes = json.loads(bind(bench/'lto-validation.json'))
    assert sizes['passed'] and sizes['LTO'] and sizes['default_flag_only']
    before_source = bind(ROOT/'build/native-video-star-baseline-v50/PunchOutNativeRewards.c').decode().replace('\r\n', '\n')
    after_source = bind(ROOT/'src/PunchOutNativeRewards.c').decode().replace('\r\n', '\n')
    for name, source in (('before', before_source), ('after', after_source)):
        assert bind(bench/(name+'.c')).decode() == '#include "PlayableStorage.h"\n'+references(source, ('ram', 'r'))
    bind(bench/'PlayableStorage.h')
    bind(bench/'sink.c')
    bind(bench/'uzebox.h')
    bind(bench/'compat.h')
    for case in sizes['results']:
        assert case['flash_growth'] == 0
        for name in ('before', 'after'):
            binary = bind(bench/(case['compiler']+'-'+name+'-lto.bin'))
            bind(bench/(case['compiler']+'-'+name+'-lto.elf'))
            assert len(binary) == case[name+'_bytes']

    release = 'd3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea'
    bind(ROOT/'dist/128k/PUNCHOUT.UZE', release)
    bind(ROOT/'default/PUNCHOUT.UZE', 'fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1')
    bind(ROOT/'docs/native_video_core.md')
    bind(Path(__file__))
    result = dict(passed=True, goal_complete=False, ship_eligible=False, new_release=False,
        release_sha256=release, current_source_sha256=source_digest(),
        host_native_core=dict(integrated=True, compared_updates=30208,
            working_and_display_OAM_exact=True, Mac_PPU_shadow_bytes=211,
            invincible=False, mid_bout_resynchronization=False),
        original_NMI_audit=dict(updates=14336, early_boundary=0xa644,
            first_C890_unsafe_fields=unsafe, geometry_vs_display_height_differences=height),
        fixes=['Star animation writes persistent working OAM',
               'Get-up submission immediately resolves the new tile stream'],
        handoff_seed_component=dict(format='VH50', extension='NV50', images=14,
            image_bytes=131072, seed_bytes=292, minimum_free_bytes=251,
            production_reader_implemented=False, selected_for_production=False),
        observed_Sandman_gap_with_seed=dict(missing_ROM_page_bytes=3072, free_bytes=251, gap_bytes=2821),
        current_selected_data='PN45/NR45 v45, 14 x 131072 bytes, minimum543 free',
        full_AVR_core_frontend_integrated=False, final_frontend_ownership_verified=False,
        full_native_foreground_verified=False, field469_handoff_verified=False,
        whole_bout_pacing_verified=False, main_and_IRQ_stack_verified=False,
        unconditional_full_body_rebuild_rejected=True,
        packaging_requirement='One padded .uze with packrom dependency= embedded assets; no EEPROM or runtime sidecars',
        source_bindings=bindings)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    output.write_text(json.dumps(result, indent=2)+'\n')
    print('PASS v50:', len(bindings), 'bindings; 30208 combined native-core updates; goal ACTIVE / INCOMPLETE')


if __name__ == '__main__':
    main()
