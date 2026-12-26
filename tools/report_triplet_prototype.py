"""Bind the resident-atlas component proofs; never publish a cartridge."""
import hashlib,json,re,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def report(name):return json.loads((ROOT/name/'validation.json').read_text())


def main():
    atlas=report('build/128k-triplet-atlas')
    colors=report('build/128k-triplets')
    scan=report('build/triplet-scanline')
    pose=report('build/triplet-pose')
    publish=report('build/triplet-publish')
    pipeline=report('build/triplet-pipeline')
    video=report('build/triplet-video')
    layout=report('build/triplet-layout')
    row=report('build/triplet-crowd-row')
    encode=report('build/triplet-crowd-encode')
    worker=report('build/triplet-crowd-worker')
    crowd_hardware=report('build/triplet-crowd-hardware')
    crowd_cache=json.loads((ROOT/'build/triplet-crowd-hardware/cache-validation.json').read_text())
    fight=report('build/triplet-fight-hardware')
    seeded=report('build/128k-triplet-seeded')
    seed_lookup=report('build/triplet-crowd-seeds')
    bout=report('build/triplet-bout-static')
    bout_build=json.loads((ROOT/'build/triplet-bout-static/build.json').read_text())
    hardware=json.loads((ROOT/'build/triplet-hardware/hardware-validation.json').read_text())
    mac=json.loads((ROOT/'build/triplet-video/mac-validation.json').read_text())
    assert atlas['storage_verified'] and atlas['verified_matches']==14
    assert all(r['passed'] for r in (colors,scan,pose,publish,pipeline,video,layout,mac,row,encode,hardware,worker))
    assert colors['source_cartridge_sha256']==atlas['source_cartridge_sha256']==sha(ROOT/'default/PUNCHOUT.UZE')
    assert scan['body_cycles']==scan['original_body_plus_black_and_cs_cycles']==1523
    assert scan['mac_entry_cycles']==77 and scan['mac_slot_with_icall_cycles']==80
    assert scan['metadata_transactions']==2 and scan['mac_command_offset']==512
    assert scan['assembly_sha256']==sha(ROOT/'build/triplet-scanline/scanline.S')
    assert scan['generator_sha256']==sha(ROOT/'tools/generate_triplet_pixels.py')
    for r,name in ((pose,'src/TripletPose.c'),(publish,'src/TripletPublish.c')):
        assert r['source_sha256']==sha(ROOT/name)
    for name,value in pipeline['source_sha256'].items():assert value==sha(ROOT/name)
    assert pipeline['elf_sha256']==sha(ROOT/'build/triplet-pipeline/pipeline.elf')
    assert pipeline['matches']==14 and pipeline['poses']==pose['poses']==539
    assert video['matches']==14 and video['case_count']==58
    assert video['c_preparation_connected'] and video['front_frame_preserved']
    assert video['sram_write_guards_verified'] and video['exact_native_video']
    assert video['exact_sync_timestamps'] and video['exact_audio_timestamps']
    assert {r['cycles'] for r in video['cases']}=={352833}
    for name,value in video['source_sha256'].items():assert value==sha(ROOT/name)
    for variant,value in video['elf_sha256'].items():
        assert value==sha(ROOT/f'build/triplet-video/{variant}/raster.elf')
    symbols={variant:load(ROOT/f'build/triplet-video/{variant}/raster.elf')[1] for variant in ('native','triplet')}
    assembly_delta=symbols['triplet']['triplet_renderer_end']-symbols['native']['triplet_renderer_end']
    assert assembly_delta==12
    assert layout['script_sha256']==sha(ROOT/'src/triplet_layout.ld')
    assert sum(r['rejected'] for r in layout['cases'])==3
    assert mac['rows']==1133 and mac['cases']==3399 and mac['row_cycles']==77
    for name,value in mac['elf_sha256'].items():assert value==sha(ROOT/name)
    assert hardware['capacity']==131072 and hardware['case_count']==58 and hardware['matches']==14
    assert all(r['size']['size']==131072 and r['probe_banks']==2 for r in hardware['runtime'])
    assert hardware['exact_native_captures'] and hardware['no_overruns'] and hardware['scanline_cycles']==1820
    for variant,value in hardware['elf_sha256'].items():assert value==sha(ROOT/f'build/triplet-hardware/{variant}/Playable.elf')
    for variant,value in hardware['cartridge_sha256'].items():assert value==sha(ROOT/f'build/triplet-hardware/{variant}/PUNCHOUT.UZE')
    for name,value in hardware['source_sha256'].items():assert value==sha(ROOT/name)
    assert row['atlas_integrated'] and row['matches']==14 and row['pose_rows']==69883 and row['cycles']==577
    assert row['source_sha256']==sha(ROOT/'src/TripletCrowdRow.s')
    assert row['elf_sha256']==sha(ROOT/'build/triplet-crowd-row/row.elf')
    assert encode['native_triplets']==4096 and encode['cases']==8206
    for name,value in encode['source_sha256'].items():assert value==sha(ROOT/name)
    assert encode['elf_sha256']==sha(ROOT/'build/triplet-crowd-encode/encode.elf')
    assert worker['compile_only'] and not worker['runtime_verified']
    for name,value in worker['source_sha256'].items():assert value==sha(ROOT/name)
    assert worker['object_sha256']==sha(ROOT/'build/triplet-crowd-worker/worker.o')
    for r in (crowd_hardware,crowd_cache,fight):
        assert r['passed'] and r['capacity']==131072 and r['diagnostic_only'] and not r['gameplay']
        for name,value in r['source_sha256'].items():assert value==sha(ROOT/name),(name,value)
    assert crowd_hardware['match_count']==14 and crowd_hardware['case_count']==2334 and crowd_hardware['exact_native_crowd']
    assert crowd_cache['match_count']==14 and crowd_cache['cache_hits']>=84 and crowd_cache['interrupted_cache_hits']>0
    for r in (crowd_hardware,crowd_cache):assert r['elf_sha256']==sha(ROOT/'build/triplet-crowd-hardware/Playable.elf')
    assert fight['elf_sha256']==sha(ROOT/'build/triplet-fight-hardware/Playable.elf')
    assert fight['paired_c_preparation_verified'] and fight['five_punch_actions_exercised']
    assert fight['smoke_core_updates']==240 and fight['steady_updates']==239 and fight['steady_missed_fields']==0
    assert fight['stack_guard_at_least']>=91 and all(v['epoch_changes']==1 for v in fight['updates'][1:])
    before=json.loads((ROOT/'build/triplet-fight-hardware/pre-boundary-fix-validation.json').read_text())
    keys=('tick','input','action','phase','mac_health','opponent_health')
    assert [{k:v[k] for k in keys} for v in fight['updates']]==[{k:v[k] for k in keys} for v in before['updates']]
    assert sum(v['epoch_changes']-1 for v in before['updates'][1:])==21
    native_index=next(i for i,v in enumerate(hardware['cases']) if (v['match'],v['pose'],v['top'],v['x'],v['mac_pose'])==(11,0,64,0,0))
    reference=Image.open(ROOT/f'build/triplet-hardware/native/held-{native_index:02}-11.png').convert('RGB')
    prepared=Image.open(ROOT/'build/triplet-fight-hardware/prepared-sandman.png').convert('RGB')
    assert prepared.size==reference.size and prepared.tobytes()==reference.tobytes()
    keys=json.loads((ROOT/'src/triplet_crowd_seed_keys.json').read_text())
    assert seeded['passed'] and seeded['matches']==14
    assert seeded['entries']==sum(len(v) for v in keys['matches'].values())
    assert seeded['seed_bytes']>=1608
    assert seed_lookup['passed'] and seed_lookup['lookups']==seeded['entries']+42 and seed_lookup['interrupt_cases']>100
    assert seed_lookup['source_sha256']==sha(ROOT/'src/TripletCrowdSeeds.inc')
    assert seed_lookup['elf_sha256']==sha(ROOT/'build/triplet-crowd-seeds/lookup.elf')
    assert seeded['minimum_free_bytes']==1363 and seeded['all_original_assets_preserved']
    for name,value in seeded['source_sha256'].items():assert value==sha(ROOT/name)
    for entry in seeded['images']:assert entry['sha256']==sha(ROOT/f"build/128k-triplet-seeded/fight-{entry['match']:02}.bin")
    assert bout['passed'] and bout['diagnostic_only'] and not bout['gameplay'] and bout['capacity']==131072
    assert bout['baked_seed_assets'] and not bout['experimental_seed_fixture'] and bout['complete_bout']
    assert (bout['updates'],bout['live_updates'],bout['missed_fields'],bout['max_gap'])==(1196,1195,0,1)
    assert bout['core_and_native_audio_connected'] and bout['stack_guard_at_least']>=91
    assert bout['source_image_sha256']==sha(ROOT/'build/128k-triplet-seeded/fight-11.bin')
    assert bout['elf_sha256']==bout_build['elf_sha256']==sha(ROOT/'build/triplet-bout-static/Playable.elf')
    for r in (bout,bout_build):
        for name,value in r['source_sha256'].items():assert value==sha(ROOT/name)
    for name,value in bout_build['generated_source_sha256'].items():assert value==sha(ROOT/name)
    images=[]
    for match in range(14):
        path=ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin'
        r=json.loads(path.with_suffix('.json').read_text());image=path.read_bytes()
        assert len(image)==r['capacity']==131072
        assert sha(path)==r['image_sha256']==pipeline['components'][match]['image_sha256']
        assert sha(path)==row['components'][match]['image_sha256']
        assert colors['matches'][match]['blue_code']==0
        tables=next(region for region in r['regions'] if region['name']=='body_rgb_tables')
        assert image[tables['address']:tables['address']+768]==(ROOT/f'build/128k-triplets/{match:02}-tables.bin').read_bytes()
        assert r['codec']['mutable_start']==colors['matches'][match]['mutable_start']
        assert all(region['address']+region['bytes']<=131072 for region in r['regions'])
        names={region['name'] for region in r['regions']}
        assert {'pose_command_cache','scanline_commands_front','scanline_commands_back','crowd_front','crowd_back','crowd_cache','crowd_index_lut'}<=names
        regions={r['name']:r for r in r['regions']}
        assert regions['pose_command_cache']['address']==130176
        assert regions['crowd_index_lut']['address']==130688 and regions['crowd_index_lut']['bytes']==384
        assert image[130688:]==(ROOT/f'build/triplet-crowd-row/indexed-{match:02}.bin').read_bytes()
        images.append(dict(match=match,used_bytes=r['used_bytes'],free_bytes=r['free_bytes'],sha256=sha(path)))
    sections=subprocess.check_output([tool('avr-objdump'),'-h',str(ROOT/'build/triplet-pipeline/pipeline.elf')],text=True)
    assert not any(int(m[1],16) for m in re.finditer(r'\s\.eeprom\s+([\da-fA-F]+)',sections))
    known=ROOT/'build/128k-current/other-punch-delivery/PORASTER.UZE'
    assert sha(known)=='2d671ebe81182c5773c7d42501fd1130b0168711e37c77f6d381bb6df1ba6f31'
    summary=dict(status='component prototype',whole_game_playable=False,
        runtime_integrated=False,field_469_handoff_verified=False,whole_bout_pacing_verified=False,
        complete_fight_raster_verified=True,c_preparation_connected_to_raster=True,
        complete_raster_cases=video['case_count'],native_video_subroutine_cycles=352833,
        full_field_video_outputs=video['video_outputs'],native_mac_rows_checked=mac['rows'],
        raster_and_mixer_flash_delta=assembly_delta,
        hardware_raster_verified=True,hardware_cases=hardware['case_count'],hardware_capture_pixels=hardware['total_pixels'],
        crowd_row_cycles=row['cycles'],crowd_row_bytes=row['text_bytes'],crowd_indexed_lut_bytes=384,
        crowd_compositor_compiled=True,live_crowd_integrated=False,
        crowd_compositor_hardware_verified=True,crowd_hardware_cases=crowd_hardware['case_count'],
        crowd_cache_hits_verified=crowd_cache['cache_hits'],
        paired_hardware_preparation_verified=True,core_smoke_updates=240,
        steady_single_field_updates=239,steady_missed_fields=0,
        unchanged_core_trace=True,preparation_capture_pixels=prepared.width*prepared.height,
        experimental_complete_neutral_bout_updates=1196,experimental_bout_missed_fields=0,
        atlas_baked_seed_bytes=seeded['seed_bytes'],atlas_baked_seed_entries=seeded['entries'],
        static_seed_lookup_interrupt_cases=seed_lookup['interrupt_cases'],
        minimum_seeded_free_bytes=seeded['minimum_free_bytes'],dynamic_crowd_cache_slots=8,
        capacity=131072,matches=14,poses=539,asset_rows_verified=atlas['verified_rows'],
        pipeline_rows_verified=pipeline['verified_rows'],raster_trials=scan['trials'],
        minimum_free_bytes=min(r['free_bytes'] for r in images),
        raster_cycles=scan['body_cycles'],native_mac_cycles=77,
        actual_spi_pipeline_max_cycles=pipeline['max_decode_and_publish_cycles'],
        interrupt_tests=pose['interrupt_cases']+publish['interrupt_cases'],
        publication_cases=publish['cases'],
        components=['build/'+name+'/validation.json' for name in
            ('128k-triplet-atlas','128k-triplets','triplet-scanline','triplet-pose','triplet-publish','triplet-pipeline','triplet-video','triplet-layout')]
            +['build/triplet-video/mac-validation.json','build/triplet-hardware/hardware-validation.json',
              'build/triplet-crowd-row/validation.json','build/triplet-crowd-encode/validation.json',
              'build/triplet-crowd-worker/validation.json','build/triplet-crowd-hardware/validation.json',
              'build/triplet-crowd-hardware/cache-validation.json','build/triplet-fight-hardware/validation.json',
              'build/128k-triplet-seeded/validation.json','build/triplet-crowd-seeds/validation.json',
              'build/triplet-bout-static/validation.json'],
        images=images,no_eeprom_allocated=True,
        shipping_cartridge_unchanged=True,verified_sandman_download_unchanged=True,
        remaining_gates=[
            'Integrate the verified fight preparation and core updates into the complete loader/main loop.',
            'Verify sustained cold crowd/profile changes and full-bout cadence beyond the 240-update diagnostic.',
            'Fit full game and new renderer together in the 60 KiB program area.',
            'Integrate all intros/scenes and fight asset loading using only banks 0 and 1.',
            'Recheck field-469 Sandman handoff, full display pixels and whole-bout pacing.',
            'Exercise all rounds, opponents, punches, knockdowns, get-ups, results and campaign flow.',
            'Pack and boot a single padded UZE with dependency= and no runtime sidecars.'])
    (ROOT/'build/128k-triplet-prototype-validation.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('images','remaining_gates','components')},indent=2))


if __name__=='__main__':main()
