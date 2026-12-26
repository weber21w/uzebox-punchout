#!/usr/bin/env python3
"""Bind direct resident records, real SPI consumers, and ROM core replays."""
import hashlib
import json
from pathlib import Path
import struct

from fuzz_fight_states import source_digest

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v52.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n')
    bindings={}
    def bind(path,digest=None):
        if not path.is_absolute():path=ROOT/path
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert digest is None or actual==digest,('Stale binding',str(path))
        assert bindings.get(str(path.resolve()),actual)==actual
        bindings[str(path.resolve())]=actual;return raw
    def report(name):
        value=json.loads(bind(ROOT/'build'/name/'validation.json'));assert value['passed'],name
        for path,digest in value.get('source_bindings',{}).items():bind(Path(path),digest)
        return value
    allocated=report('native-direct-allocated-v52')
    records=[report('native-direct-records-'+cc+'-v52') for cc in ('avr','gcc16')]
    metadata=[report('native-direct-metadata-'+cc+'-v52') for cc in ('avr','gcc16')]
    seeds=[report('native-direct-seed-'+cc+'-v52') for cc in ('avr','gcc16')]
    core=[report('native-direct-core'+suffix+'-v52') for suffix in ('','-exhausted','-getup')]
    diagonal=report('native-direct-diagonal-v52')
    assert allocated['image_ABI']=='PN52' and allocated['packet_directory']=='PT52'
    assert allocated['metadata_format']=='NR52' and allocated['record_reference_kind']=='TR47_ID'
    assert allocated['all_opponent_ROM_banks_complete'] and allocated['minimum_free_bytes']==6091
    assert len(allocated['cases'])==14 and not allocated['production_selected']
    for case in allocated['cases']:
        match=case['match'];folder=ROOT/'build/native-direct-allocated-v52'
        layout=json.loads(bind(folder/f'fight-{match:02}.json'))
        image=bind(folder/f'fight-{match:02}.bin',case['sha256'])
        assert len(image)==131072 and image[32768:32772]==b'PN52'
        assert image[31232+398:31232+402]==b'NR52'
        assert image[31232+437:31232+441]==b'PT52'
        assert image[31232+480:31232+484]==b'NV51'
        map_at=struct.unpack_from('<I',image,31232+321)[0]
        pages=struct.unpack_from('<32H',image,map_at)
        assert all(page<512 for page in pages)
        assert layout['free_bytes']==case['free_bytes'] and layout['record_reference_kind']=='TR47_ID'
    for value in records:
        assert value['host_all_records']==value['AVR_all_records']==38053
        assert value['AVR_all_records_exhaustive'] and value['AVR_calls']==76845
        assert value['physical_kernel_SPI'] and value['timed_completed_transfers']
        assert value['minimum_SPI_read_gap']>=16 and value['caller_state_bytes']==16
        assert value['caller_cache_bytes']==value['new_static_SRAM_bytes']==0
        assert value['atomic_outputs_and_ABI_guards'] and value['AVR_receive_faults']>0
    for value in metadata:
        assert value['host_selection_queries']==313944 and value['host_accepted_queries']==249302
        assert value['host_logical_bytes']==99184 and value['AVR_selection_queries']==896
        assert value['physical_kernel_SPI'] and value['legacy_constructors_reject_direct_images']
    for value in seeds:
        assert value['profiles']==14 and value['physical_RAM_bytes_tested']==[816,2048]
        assert value['all_failures_preserve_all_RAM'] and value['real_kernel_SPI']
        assert value['host_calls']==331 and value['AVR_receive_faults']==327
        assert value['new_static_SRAM_bytes']==0 and value['minimum_SPI_read_gap']>=16
    assert [r['matching_updates'] for r in core]==[14336,1536,1536]
    assert [len(r['cases']) for r in core]==[28,3,2]
    for value in [*core,diagonal]:
        assert value['resident_ROM_reads'] and value['production_sparse_ROM_reader']
        assert not value['full_ROM_read_fallback'] and value['real_seed_reader_integrated']
        assert value['original_ROM_executed'] and not value['invincible']
        assert not value['mid_bout_resynchronization'] and value['working_and_display_OAM_compared']
        assert value['Mac_shadow_bytes_per_update']==211
        for case in value['cases']:
            assert case['first_difference'] is None and case['matching_updates']==case['requested_updates']
    for suffix in ('','-exhausted','-getup'):
        replay=bind(ROOT/f'build/native-direct-core{suffix}-v52/replay.c')
        assert b'movement_prg' not in replay and b'movement_rom' not in replay
        assert b'PO_TableReset()' in replay and b'assert(!po_error)' in replay
    assert len(diagonal['directional_blocks'])==28 and len(diagonal['input_chunks'])==5
    assert {c['match'] for c in diagonal['cases']}=={0,1,11}
    assert {c['scenario'] for c in diagonal['cases']}=={'fresh','exhausted'}
    assert diagonal['matching_updates']==10380 and len(diagonal['cases'])==30
    release='d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea'
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',release)
    bind(ROOT/'default/PUNCHOUT.UZE','fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1')
    bind(ROOT/'docs/native_direct_records.md');bind(Path(__file__))
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,release_sha256=release,
        current_source_sha256=source_digest(),
        resident_images=dict(format='PN52/PT52/NR52/NV51',profiles=14,bytes_per_image=131072,
            minimum_free_bytes=6091,all_opponent_8KiB_banks_complete=True,production_selected=False),
        direct_record_consumer=dict(exhaustive_AVR_records=38053,compilers=[r['compiler'] for r in records],
            max_decode_clocks=[max(t['max_decode_clocks'] for t in r['per_profile_timings']) for r in records],
            max_describe_clocks=[max(t['max_describe_clocks'] for t in r['per_profile_timings']) for r in records],
            component_stack_bytes=[r['maximum_component_stack_bytes'] for r in records],state_bytes=16,cache_bytes=0),
        metadata_consumer=dict(host_queries=313944,AVR_sample_queries_per_compiler=896,
            legacy_image_format_kept_separate=True),
        resident_host_core=dict(exact_updates=sum(r['matching_updates'] for r in core),profiles=14,
            production_sparse_reader=True,full_ROM_fallback=False,real_seed_reader=True,
            working_and_display_OAM_exact=True,Mac_PPU_shadow_bytes=211),
        resident_diagonals=dict(exact_updates=diagonal['matching_updates'],matches=[0,1,11],
            blocks_per_stream=28,stagger_polls=list(range(-3,4)),fresh_and_exhausted=True),
        Sandman_resident_data_gap_bytes=0,full_AVR_core_frontend_integrated=False,
        final_frontend_ownership_verified=False,full_native_foreground_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,main_and_IRQ_stack_verified=False,
        unconditional_full_body_rebuild_rejected=True,
        packaging_requirement='One padded .uze with packrom dependency= embedded assets; no EEPROM or runtime sidecars',
        source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v52:',len(bindings),'bindings;',result['resident_host_core']['exact_updates']+diagonal['matching_updates'],
        'resident core/diagonal updates; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
