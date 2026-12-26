#!/usr/bin/env python3
"""Bind the executed fight palette fix and expanded foreground checks."""
import hashlib
import importlib.util
import json
from pathlib import Path

from generate_triplet_pixels import resident_generate

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v53.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n')
    bindings={}
    def bind(path,digest=None):
        if not path.is_absolute():path=ROOT/path
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert digest is None or digest==actual,('Stale binding',str(path))
        assert bindings.get(str(path.resolve()),actual)==actual
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():bind(Path(source),digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v52.json')
    assert not previous['goal_complete'] and not previous['ship_eligible']
    palette=report(ROOT/'build/native-fight-palette-v53/validation.json')
    assert palette['original_ROM_executed'] and palette['profiles']==14 and palette['sprite_palette_entries']==224
    assert palette['profile10_projection_failure_resolved'] and palette['old_opaque_projection_assertion_retained']
    assert palette['legacy_atlas_colors_unchanged'] and not palette['post_entry_repairs']
    dispatch=report(ROOT/'build/native-row-dispatch-v53/validation.json')
    assert dispatch['captured_fields']==8566 and dispatch['semantic_rows_checked']==1233504
    assert dispatch['conflicting_keys']==0
    for name,digest in dispatch['output_sha256'].items():bind(ROOT/'build/native-row-dispatch-v53'/name,digest)
    for name in ('groups.json','plans.json'):
        assert bind(ROOT/'build/native-row-dispatch-v53'/name)==bind(ROOT/'build/native-row-dispatch-v42'/name)
    checks=[report(ROOT/'build'/name/'validation.json') for name in
        ('native-row-all-foreground-v53','native-row-all-foreground-gcc16-v53')]
    for value in checks:
        assert value['foreground_metadata_fuzz_all_profiles'] and len(value['cases'])==14
        assert value['known_native_foreground_palette_projection_failure_match'] is None
        assert value['selection_runs_in_C'] and value['operand_decoder_runs_in_C'] and value['physical_SPI_AVR_lookup']
        assert value['AVR_C_resolves']==272 and value['AVR_context_stream_batches']==112
        assert value['AVR_predictor_SPI_abort_recoveries']==14 and value['AVR_SPI_epoch_events']>0
        assert not value['metadata_fuzz_is_new_ROM_gameplay_execution'] and not value['full_campaign_native_foreground_verified']
        for case in value['cases']:
            assert case['metadata_fuzz_cases']==4096 and case['metadata_fuzz_sprite_banks']==list(range(32))
        assert {c['match'] for c in value['cases'] if c['executed_ROM_foreground_corpus']}=={0,1}
    archive=ROOT/'build/native-direct-raster-rejected-v53'
    module_path=archive/'native_direct_pixels.py';bind(module_path)
    for name in ('generate_triplet_pixels.py','native_mac_strip.py'):bind(ROOT/'tools'/name)
    spec=importlib.util.spec_from_file_location('rejected_direct_pixels',module_path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    _,schedule=module.generate();stored=json.loads(bind(archive/'schedule.json'))
    assert schedule==stored and not schedule['complete'] and schedule['stored_pixels']==48 and schedule['metadata_bytes']==0
    assert schedule['video_output_cycles']==resident_generate()[1]['video_output_cycles']
    pool=bind(archive/'full-record-pool.bin');assert len(pool)==55913
    image=bind(ROOT/'build/native-video-seed-allocated-v51/fight-11.bin')
    keys=json.loads(bind(ROOT/'build/native-packed-allocated-v52/keys-11.json'))
    assert len(keys)==3223 and all(image[at:at+22] in pool for at in keys)
    baseline=bind(ROOT/'build/native-palette-baseline-v52/native_port_palette.py')
    assert b'p.masked[16:32]' in baseline
    bind(ROOT/'build/native-row-test-baseline-v52/test_native_row_packed.py')
    bind(ROOT/'docs/native_fight_palette.md');bind(Path(__file__))
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,
        release_sha256=previous['release_sha256'],
        previous_current_checkpoint='native-motion-verification-v52.json',
        resident_images=previous['resident_images'],resident_host_core=previous['resident_host_core'],
        resident_diagonals=previous['resident_diagonals'],
        fight_palette=dict(original_ROM_executed=True,profiles=14,sprite_entries=224,
            profile10_failure_resolved=True,opaque_guard_retained=True,legacy_art_unchanged=True),
        semantic_dispatch=dict(captured_fields=8566,semantic_rows=1233504,conflicts=0,groups_and_plans_unchanged=True),
        foreground_metadata=dict(profiles=14,sprite_banks=list(range(32)),
            synthetic_queries_per_compiler=sum(c['metadata_fuzz_cases'] for c in checks[0]['cases']),
            accepted_synthetic_pixel_rows_per_compiler=sum(c['metadata_fuzz_pixel_rows'] for c in checks[0]['cases']),
            host_C_resolves=[r['host_C_resolves'] for r in checks],AVR_C_resolves_per_compiler=272,
            executed_gameplay_foreground_profiles=[0,1],full_game_foreground_verified=False),
        renderer_experiment=dict(selected=False,schedule_complete=False,rgb_stores_scheduled=48,
            required_rgb_stores=64,full_record_pool_bytes=55913,full_record_pool_saved_bytes=20,
            scope='Only this scheduling heuristic was rejected; no impossibility claim'),
        full_AVR_core_frontend_integrated=False,field469_handoff_verified=False,
        whole_bout_pacing_verified=False,main_and_IRQ_stack_verified=False,
        packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v53:',len(bindings),'bindings; executed palette corrected; all-profile foreground metadata; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
