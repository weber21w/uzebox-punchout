#!/usr/bin/env python3
"""Bind the v47 component checkpoint without claiming a playable release."""
import hashlib
import json
from pathlib import Path

from fuzz_fight_states import source_digest
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'build/native-motion-verification-v47.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n')
    bindings = {}
    def bind(path, expected=None):
        path = path if path.is_absolute() else ROOT/path
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None:
            assert digest == expected, ('Stale binding', str(path), digest, expected)
        previous = bindings.get(str(path.resolve()), digest)
        assert previous == digest
        bindings[str(path.resolve())] = digest
        return raw
    def report(folder):
        path = ROOT/'build'/folder/'validation.json'
        value = json.loads(bind(path))
        assert value['passed'], path
        for name, digest in value.get('source_bindings', {}).items():
            bind(Path(name), digest)
        return value

    rows = report('native-packet-rows-v47')
    compilers = [report('native-packet-avr-v47'), report('native-packet-gcc16-v47')]
    palette = report('native-framebuffer-palette-v47')
    lookup = report('native-framebuffer-palette-v47/lookup')
    phase = report('native-framebuffer-phase-v47')
    milp = report('native-framebuffer-milp-v47')
    dynamic = report('native-framebuffer-dynamic-v47')
    normal = report('native-packet-raster-normal-v47')
    tired = report('native-packet-raster-tired-v47')
    edges = report('native-packet-edges-v47')
    assert rows['all14_normal_tired_records_retained'] and len(rows['cases']) == 14
    assert all(c['physical_SPI_assembly'] and c['physical_AVR_stack'] for c in compilers)
    assert all(c['output_atomic_on_failure'] and not c['runtime_integrated'] for c in compilers)
    assert palette['common_normal_tired_code_assignment'] and dynamic['all_input_rows_roundtripped']
    assert lookup['all14_allocated_images']
    raster_cases = normal['corpus_cases'] + tired['corpus_cases']
    assert {(c['match'],c['tired']) for c in raster_cases} == {(m,t) for m in range(14) for t in (False,True)}
    assert all(c['pixel_sync_audio_timing_exact'] and c['captured_pixels_exact'] for c in raster_cases)
    assert normal['renderer_text_bytes'] == tired['renderer_text_bytes'] == 552
    first = ROOT/'build/native-packet-raster-normal-v47/packet'
    for second in (ROOT/'build/native-packet-raster-tired-v47/packet',
                   ROOT/'build/native-packet-raster-v47/packet'):
        # ELF source-path records can differ; compare executable bytes plus
        # every decoded instruction and symbol address used by the tests.
        assert bind(first/'raster.bin') == bind(second/'raster.bin')
        assert load(first/'raster.elf') == load(second/'raster.elf')

    rom = '0435f6d9bcfeb474a592c3a950530a99c03a6f6cacff793dc88f822bb8cc6952'
    release = 'd3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea'
    bind(ROOT/'assets/punchout.nes',rom)
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',release)
    bind(ROOT/'default/PUNCHOUT.UZE','fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1')
    fuzz = []
    for folder in ('mac-motion-fresh-fuzz-v47','mac-motion-diagonal-v47'):
        result = report(folder)
        assert result['source_sha256'] == source_digest()
        build = result['build']
        assert build['rom_sha256'] == rom
        root = ROOT/'build'/folder
        bind(root/'build-state.json')
        # The build records replay.c followed by Core.c.
        assert hashlib.sha256(bind(root/'replay.c')+bind(root/'Core.c')).hexdigest() == build['harness_sha256']
        for name, digest in build['executables_sha256'].items():
            bind(root/name,digest)
        bind(ROOT/'tools/fuzz_fight_states.py',build['tool_sha256'])
        bind(ROOT/'tools'/('fuzz_mac_motion.py' if folder == 'mac-motion-fresh-fuzz-v47' else 'fuzz_mac_diagonal.py'),
             result['tool_sha256'] if 'tool_sha256' in result else None)
        for case in result['cases']:
            assert case['source_sha256'] == source_digest()
            assert case['first_difference'] is None and case['reference_unavailable'] is None
            assert case['requested_updates'] == case['compared_updates'] == case['matching_updates']
            bind(root/case['entry_file'],case['entry_sha256'])
            bind(root/case['input_file'],case['input_sha256'])
        fuzz.append(result)

    allocated = ROOT/'build/native-row-linear-allocated-v45'
    manifests = []
    for match in range(14):
        image = bind(allocated/f'fight-{match:02}.bin')
        manifest = json.loads(bind(allocated/f'fight-{match:02}.json'))
        assert len(image) == manifest['capacity'] == 131072
        assert manifest['image_ABI'] == 'PN45'
        assert hashlib.sha256(image).hexdigest() == manifest['sha256']
        manifests.append(manifest)
    budget = json.loads(bind(ROOT/'build/native-components-avr-v46/budget.json'))
    bind(Path(__file__))
    bind(ROOT/'docs/native_packet_renderer.md')
    result = dict(passed=True, goal_complete=False, runtime_integrated=False, ship_eligible=False,
        new_release=False, release_sha256=release, ROM_sha256=rom,
        current_source_sha256=source_digest(), source_bindings=bindings,
        fresh_ROM_fuzz=dict(cases=sum(len(f['cases']) for f in fuzz),
                            matching_updates=sum(f['matching_updates'] for f in fuzz),
                            original_ROM_executed=True, host_core_only=True,
                            mid_bout_resynchronization=False),
        selected_allocated_data=dict(format='PN45/NR45', images=14, bytes_per_image=131072,
                                     minimum_free_bytes=min(m['free_bytes'] for m in manifests)),
        new_TR47_component=dict(allocated=False, normal_tired_records=sum(c['records'] for c in rows['cases']),
                                minimum_saved_bytes=rows['minimum_saved_bytes'],
                                Sandman_saved_bytes=rows['cases'][11]['saved_bytes'],
                                AVR_compiler_cases=[c['AVR_cases'] for c in compilers]),
        experimental_framebuffer=dict(selected=False, allocated=False, renderer_text_bytes=552,
             captured_normal_tired_rows=sum(c['rows'] for c in raster_cases),
             raster_calls=sum(c['raster_calls'] for c in raster_cases), edge_cases=len(edges['cases']),
             pixel_sync_audio_timing_exact=True, physical_AVR_stack=True,
             timing_origin='First HSYNC falling edge; entry latency and absolute field phase unverified',
             full_native_foreground_verified=False, live_producer_verified=False,
             whole_bout_pacing_verified=False),
        last_full_diagnostic=dict(checkpoint='v46', flash=budget['flash'],
                                  budget=budget['flash_budget'], over_bytes=budget['flash_over'],
                                  runtime_verified=False),
        packaging_requirement='One padded .uze with packrom dependency= embedded payload; no runtime sidecars or EEPROM')
    for name, digest in bindings.items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == digest
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',len(bindings),'bindings;',result['fresh_ROM_fuzz'],result['experimental_framebuffer'],flush=True)


if __name__ == '__main__':
    main()
