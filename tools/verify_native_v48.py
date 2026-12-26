#!/usr/bin/env python3
"""Verify the PH48 encoder/raster checkpoint without declaring a release."""
import hashlib
import json
from pathlib import Path

from fuzz_fight_states import source_digest
from pose_avr_test_cpu import load

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v48.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n')
    bindings={}
    def bind(path,digest=None):
        path=path if path.is_absolute() else ROOT/path
        raw=path.read_bytes()
        actual=hashlib.sha256(raw).hexdigest()
        assert digest is None or actual==digest,('Stale binding',str(path))
        assert bindings.get(str(path.resolve()),actual)==actual
        bindings[str(path.resolve())]=actual
        return raw
    def report(name):
        value=json.loads(bind(ROOT/'build'/name/'validation.json'))
        assert value['passed'],name
        for path,digest in value.get('source_bindings',{}).items():
            bind(Path(path),digest)
        return value
    hashed=report('native-palette-hash-v48')
    ctests=[report('native-palette-run-avr-v48'),report('native-palette-run-gcc16-v48')]
    rasters=[report('native-palette-raster-normal-v48'),report('native-palette-raster-tired-v48')]
    smoke=report('native-palette-raster-smoke-v48')
    default=report('native-palette-raster-default-v48')
    edges=report('native-palette-edges-v48')
    pipeline=report('native-palette-shared-pipeline-v48')
    # Nested pixel provenance is independently bound, rather than treating a
    # hash of an old report as proof that its inputs are still current.
    report('native-framebuffer-palette-v47/lookup')
    assert hashed['format']=='PH48' and len(hashed['cases'])==14
    assert all(c['table_bytes']==204 and c['private_slots_excluded'] for c in hashed['cases'])
    assert all(c['AVR_lookup_keys']==114688 and c['host_captured_rows']==131420 for c in ctests)
    assert all(c['physical_AVR_stack'] and c['new_static_SRAM_bytes']==0 for c in ctests)
    assert all(r['renderer_text_bytes']==564 for r in (*rasters,smoke,default))
    cases=[c for raster in rasters for c in raster['corpus_cases']]
    assert len(cases)==28 and {(c['match'],c['tired']) for c in cases}=={(m,t) for m in range(14) for t in (False,True)}
    assert all(c['captured_pixels_exact'] and c['pixel_sync_audio_timing_exact'] for c in cases)
    first=ROOT/'build/native-palette-raster-normal-v48/packet'
    for folder in ('native-palette-raster-tired-v48','native-palette-raster-smoke-v48'):
        second=ROOT/'build'/folder/'packet'
        assert bind(first/'raster.bin')==bind(second/'raster.bin')
        assert load(first/'raster.elf')==load(second/'raster.elf')
    _,symbols=load(first/'raster.elf')
    assert symbols['po_packet_colors']==pipeline['local_palette_address']==0xe51
    assert pipeline['table_plus_pixels_bytes']==446<=pipeline['old_po_lines_bytes']==448
    assert len(pipeline['cases'])==6 and len(edges['cases'])==36
    assert all(c['actual_AVR_encoded_packets'] and c['shared_C_and_raster_memory'] and
               c['shared_local_palette'] and c['OAM_page_preserved'] and c['pixels_sync_audio_exact']
               for c in pipeline['cases'])
    available=min(pipeline['optimistic_nominal_60Hz_field_clocks']-c['raster_call_clocks'] for c in pipeline['cases'])
    assert pipeline['full_body_SPI_data_write_floor_clocks']==195840>available
    assert all(c['first144_fixture_rows_encoding_clocks']>available for c in pipeline['cases'])

    rom='0435f6d9bcfeb474a592c3a950530a99c03a6f6cacff793dc88f822bb8cc6952'
    release='d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea'
    bind(ROOT/'assets/punchout.nes',rom)
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',release)
    bind(ROOT/'default/PUNCHOUT.UZE','fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1')
    fuzz=[]
    for name in ('mac-motion-final-v48','mac-motion-final-fresh-v48'):
        value=report(name)
        assert value['source_sha256']==source_digest()
        build=value['build']
        assert build['rom_sha256']==rom
        folder=ROOT/'build'/name
        bind(folder/'build-state.json')
        assert hashlib.sha256(bind(folder/'replay.c')+bind(folder/'Core.c')).hexdigest()==build['harness_sha256']
        bind(ROOT/'tools/fuzz_fight_states.py',build['tool_sha256'])
        bind(ROOT/'tools/fuzz_mac_motion.py',value['tool_sha256'])
        for file,digest in build['executables_sha256'].items():
            bind(folder/file,digest)
        for case in value['cases']:
            assert not case['invincible'] and case['first_difference'] is None and case['reference_unavailable'] is None
            assert case['requested_updates']==case['compared_updates']==case['matching_updates']
            bind(folder/case['entry_file'],case['entry_sha256'])
            bind(folder/case['input_file'],case['input_sha256'])
        fuzz.append(value)
    # The new palette module is absent from the replayed movement build.
    # Preserve the exact executable harness source comparison with v47.
    for file in ('Core.c','replay.c'):
        assert bind(ROOT/'build/mac-motion-final-v48'/file)==bind(ROOT/'build/mac-motion-fresh-fuzz-v47'/file)
    allocated=ROOT/'build/native-row-linear-allocated-v45'
    free=[]
    for match in range(14):
        layout=json.loads(bind(allocated/f'fight-{match:02}.json'))
        image=bind(allocated/f'fight-{match:02}.bin',layout['sha256'])
        assert len(image)==layout['capacity']==131072 and layout['image_ABI']=='PN45'
        free.append(layout['free_bytes'])
    budget=json.loads(bind(ROOT/'build/native-components-avr-v46/budget.json'))
    bind(ROOT/'build/native-components-avr-v46/Playable.elf',budget['elf_sha256'])
    bind(ROOT/'docs/native_palette_encoder.md')
    bind(ROOT/'docs/native_packet_renderer.md')
    bind(Path(__file__))
    result=dict(passed=True,goal_complete=False,runtime_integrated=False,ship_eligible=False,
        new_release=False,release_sha256=release,ROM_sha256=rom,current_source_sha256=source_digest(),
        source_bindings=bindings,
        fresh_ROM_fuzz=dict(cases=sum(len(v['cases']) for v in fuzz),
            matching_updates=sum(v['matching_updates'] for v in fuzz),original_ROM_executed=True,
            host_core_only=True,mid_bout_resynchronization=False),
        PH48_encoder=dict(table_bytes=204,caller_state_bytes=5,slot_state_bytes=5,
            per_compiler_AVR_lookup_keys=114688,per_compiler_host_captured_rows=131420,
            per_compiler_AVR_span_calls=[c['timings']['PO_NativePalette_EncodeSpan']['calls'] for c in ctests],
            GCC7_test_text=ctests[0]['linked_test_text_bytes'],GCC16_test_text=ctests[1]['linked_test_text_bytes']),
        packet_raster=dict(text_bytes=564,local_palette_address=0xe51,
            captured_normal_tired_rows=sum(c['rows'] for c in cases),
            actual_AVR_C_to_raster_fixture_rows=sum(c['fixture_rows'] for c in pipeline['cases']),
            shared_memory_verified=True,full_target_memory_verified=False,
            pixels_sync_audio_exact=True,absolute_field_entry_verified=False),
        timing_decision=dict(unconditional_full_body_rebuild_rejected=True,
            SPI_data_write_floor_clocks=195840,optimistic_available_clocks=available,
            dirty_span_liveness_and_publication_verified=False,whole_bout_pacing_verified=False),
        selected_data=dict(format='PN45/NR45',images=14,bytes_per_image=131072,minimum_free_bytes=min(free)),
        last_full_diagnostic=dict(checkpoint='v46',flash=budget['flash'],flash_budget=budget['flash_budget'],
            over_bytes=budget['flash_over'],runtime_verified=False),
        original_field469_verified=False,full_native_foreground_verified=False,
        packaging_requirement='One padded .uze with packrom dependency= embedded assets; no EEPROM or runtime sidecars')
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',len(bindings),'bindings;',result['fresh_ROM_fuzz'],result['packet_raster'],result['timing_decision'],flush=True)


if __name__=='__main__':
    main()
