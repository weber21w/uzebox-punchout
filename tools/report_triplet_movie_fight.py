"""Bind the entrance/fight milestone to its exact padded development UZE."""
import hashlib,json
from pathlib import Path
from probe_128k_round_buffers import ROOT

BASE=ROOT/'build/triplet-movie-fight'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def report():
    build=json.loads((BASE/'build.json').read_text());cart=BASE/'PORASTER.UZE';elf=BASE/'Playable.elf'
    assert sha(cart)==build['cartridge_sha256'] and sha(elf)==build['elf_sha256']
    for group in ('source_sha256','object_sha256'):
        for name,digest in build[group].items():assert sha(ROOT/name)==digest,('changed build input',name)
    payload=(BASE/'resource.bin').read_bytes();uze=cart.read_bytes()
    assert len(uze)%512==0 and uze[0x199]==2 and uze[61952:]==payload
    assert sha(BASE/'resource.bin')==build['relocated_resource_sha256']
    assert sha(ROOT/build['resource_path'])==build['source_resource_sha256']
    assert build['flash']<=61440 and build['no_eeprom_code']
    proofs={};snapshots=[]
    for mode in ('normal','slow'):
        path=BASE/mode/'validation.json';r=json.loads(path.read_text());proofs[mode]=sha(path)
        assert r['passed'] and r['compiled_entry_fixture'] and not r['complete_game']
        assert r['cartridge_sha256']==build['cartridge_sha256'] and r['elf_sha256']==build['elf_sha256']
        assert r['source_sha256']==sha(ROOT/'tools/test_triplet_movie_fight.py')
        assert r['capacity']==131072 and not r['ram_injection'] and r['live_field']==469
        assert len(r['commits'])==116 and r['commits'][-1]==468
        assert not r['core_differences'] and r['screenshot_difference'] is None
        assert not r['missed'] and r['stack_guard_at_least']>=32
        observations={v['marker']:v for v in r['observations']}
        assert observations['scan']['counter']==observations['fight']['counter']
        assert (observations['update']['epoch']-observations['scan']['epoch'])&255==1
        assert (observations['second_update']['epoch']-observations['update']['epoch'])&255==1
        bout=r['whole_bout'];assert bout['updates']==979 and bout['phase']==4 and not bout['missed_fields']
        assert bout['native_pose_trace_exact'] and len(bout['pacing'])==977 and all(v['raster_delta']==1 for v in bout['pacing'])
        snapshots.append(dict(mode=mode,stack_guard=r['stack_guard_at_least'],prepared_core_field=r['prepared_core_field']))
    for name,count in (('native-margins-roster-validation.json',84),('native-margins-sandman-validation.json',117)):
        path=ROOT/'build/triplet-movie-raster'/name;r=json.loads(path.read_text());assert r['passed'] and len(r['cases'])==count
        assert r['exact_native_captures'] and r['scanline_cycles']==1820 and r['no_overruns']
        for key,digest in r['source_sha256'].items():assert sha(ROOT/key)==digest,('changed raster source',key)
        for key,digest in r['resource_sha256'].items():assert sha(ROOT/key)==digest,('changed resource',key)
        assert r['resource_sha256'][build['resource_path']]==build['source_resource_sha256']
        proofs[name]=sha(path)
    result=dict(passed=True,development_only=True,complete_game=False,compiled_entry_fixture=True,
        original_campaign_connected=False,capacity=131072,single_padded_uze=True,packrom_dependency=True,
        runtime_sidecars_required=False,ram_injection_required=False,no_eeprom_code=True,
        movie_commits_exact=116,native_movie_frames_captured=117,first_fight_raster_field=469,
        opening_core_exact=True,opening_native_frame_exact=True,whole_bout_updates=979,
        repeated_or_skipped_fight_rasters=0,normal_and_slow_sd=True,flash=build['flash'],flash_free=build['flash_free'],
        cartridge_sha256=build['cartridge_sha256'],elf_sha256=build['elf_sha256'],proof_sha256=proofs,snapshots=snapshots)
    (BASE/'validation.json').write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':print(json.dumps(report(),indent=2))
