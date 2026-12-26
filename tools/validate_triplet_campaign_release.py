"""Gate the single-file 128K campaign using artifact-bound runtime evidence.

Unchanged-engine component reports may be reused only when their exact ELF,
source cartridge and every resource they exercise are verified. The complete
first-entrance and round-return sweeps must test the final cartridge itself.
"""
import argparse,hashlib,json,re,struct,subprocess
from pathlib import Path
from avr_tools import tool
from probe_128k_round_buffers import DIRECTORY,resource

ROOT=Path(__file__).resolve().parents[1]
NATIVE_SHA='fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1'

def sha(data):return hashlib.sha256(data).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign-recovery-music-feet')
    p.add_argument('--evidence-base',type=Path,default=ROOT/'build/triplet-campaign-recovery-music-feet')
    p.add_argument('--repro',type=Path,default=ROOT/'build/triplet-campaign-native-defense-repro')
    args=p.parse_args();base=args.base.resolve();evidence=args.evidence_base.resolve();repro=args.repro.resolve()
    target=base/'release-validation.json';target.unlink(missing_ok=True)
    cart=(base/'PUNCHOUT.UZE').read_bytes();elf=sha((base/'Playable.elf').read_bytes());program=(base/'Playable.bin').read_bytes()
    package=json.loads((base/'package.json').read_text());budget=json.loads((base/'budget.json').read_text())
    assert package['cartridge_sha256']==sha(cart) and package['elf_sha256']==elf==budget['elf_sha256']
    assert package['capacity']==131072 and budget['flash']==len(program)<=61440
    assert not budget['compiled_entry_fixture'] and budget['mixed_row_maps']
    assert cart[512:512+len(program)]==program and cart[:6]==b'UZEBOX' and cart[0x199]==2 and len(cart)%512==0
    assert package['single_padded_uze'] and package['packrom_dependency'] and not package['runtime_sidecars_required']
    assert sha((ROOT/'default/PUNCHOUT.UZE').read_bytes())==NATIVE_SHA
    assert len(package['resources'])==114
    for r in package['resources']:assert sha(resource(cart,r['index']))==r['sha256']
    assert all(len(resource(cart,i))==131072 for i in range(14))
    movies=[]
    for i in (*range(53,81),*range(82,96)):
        data=resource(cart,i);offset=0 if i>=82 else struct.unpack_from('<H',data,288)[0]*512
        movie=data[offset:];assert movie[:4]==b'TMI6' and movie[35] in (0,32,128,160)
        assert movie[1024+11764:1024+11764+38]==movie[:38]
        entry=package['resources'][i];assert (entry['sector']+offset//512)%128==121
        movies.append(dict(resource=i,single_map=bool(movie[35]&128)))
    symbols=subprocess.check_output([tool('avr-nm'),'-S',str(base/'Playable.elf')],text=True)
    assert not re.search(r'\b(?:(?:Read|Write|Format|Init)Eeprom\w*|eeprom_\w+)$',symbols,re.M)

    assert (repro/'PUNCHOUT.UZE').read_bytes()==cart,'Rebuilt cartridge differs'
    assert (repro/'Playable.bin').read_bytes()==program,'Rebuilt program differs'
    rebuilt=json.loads((repro/'package.json').read_text());assert rebuilt['cartridge_sha256']==sha(cart)
    for group in ('source_sha256','object_sha256'):
        for name,expected in rebuilt[group].items():assert sha((ROOT/name).read_bytes())==expected,('Rebuild input changed',name)
    rebuilt_budget=json.loads((repro/'budget.json').read_text())
    for name,expected in rebuilt_budget['shared_source_sha256'].items():assert sha((ROOT/name).read_bytes())==expected,('Compiler source changed',name)
    for name,expected in rebuilt_budget['generated_source_sha256'].items():assert sha((repro/name).read_bytes())==expected,('Generated input changed',name)
    host=[]
    for folder,count in (('triplet-first-movies-repro-final',14),('triplet-movies-repro-final',28)):
        path=ROOT/'build'/folder/'validation.json';r=json.loads(path.read_text());assert r['passed'] and r['cases']==count
        for name,expected in r['source_sha256'].items():assert sha((ROOT/name).read_bytes())==expected,('Host source changed',name)
        assert len(list(path.parent.glob('m*-r*.json')))==count
        for metadata in path.parent.glob('m*-r*.json'):
            item=json.loads(metadata.read_text());assert item['passed']
            assert sha(metadata.with_suffix('.bin').read_bytes())==item['resource_sha256']
            assert item['live_fight_assets_preserved'] and item['fight_crowd_buffers_preserved']
        host.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path.read_bytes()),cases=count))

    proof_cart=(evidence/'PUNCHOUT.UZE').read_bytes();proof_sha=sha(proof_cart)
    assert sha((evidence/'Playable.elf').read_bytes())==elf
    assert (evidence/'Playable.bin').read_bytes()==program
    common=list(range(53))+list(range(81,114))
    used={};reports=[]
    def read(folder,name,resources=None):
        path=folder/name;r=json.loads(path.read_text());assert r['passed'],path
        if resources is None:
            assert r['cartridge_sha256']==sha(cart),(name,'Final cartridge required')
            if 'elf_sha256' in r:assert r['elf_sha256']==elf
        else:
            if 'cartridge_sha256' in r:assert r['cartridge_sha256']==proof_sha,(name,'Evidence cartridge changed')
            for i in resources:
                assert resource(proof_cart,i)==resource(cart,i),(name,'Resource changed',i)
                used[i]=sha(resource(cart,i))
            if isinstance(r.get('elf_sha256'),str):assert r['elf_sha256']==elf
        reports.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path.read_bytes()),
            source_cartridge_sha256=r.get('cartridge_sha256'),resources=resources))
        return r

    for mode in ('normal','slow'):
        r=read(base,f'roster-{mode}/validation.json');assert r['all_first_entrances'] and len(r['cases'])==14
        for case in r['cases']:
            assert case['passed'] and case['late']==0
            path=ROOT/case['report'];assert sha(path.read_bytes())==case['report_sha256']
        r=read(base,f'returns-{mode}/validation.json');assert r['all_returns'] and len(r['cases'])==28
        assert {(v['match'],v['round']) for v in r['cases']}=={(m,n) for m in range(14) for n in (2,3)}
        assert all(v['passed'] and not v['violations'] and v['native_rgb_frames']==3 and v['pacing']==[1,1,1] for v in r['cases'])
        r=read(evidence,f'bouts-{mode}/validation.json',common)
        assert r['all_opponents'] and r['every_publication_observed'] and not r['ram_injection']
        assert len(r['cases'])==14 and all(not v['gaps'] for v in r['cases'])
        r=read(evidence,f'inputs-{mode}/validation.json',common+[64]);assert r['all_punch_types'] and len(r['cases'])==5
        for case in r['cases']:
            path=ROOT/case['report'];assert sha(path.read_bytes())==case['report_sha256']
            v=json.loads(path.read_text());assert v['cartridge_sha256']==proof_sha and v['elf_sha256']==elf
            assert v['first_fight_raster_exact'] and v['handoff']==469 and not v['spi_ram_injection']
            assert v['whole_bout']['native_pose_trace_exact'] and all(vv['raster_delta']==1 for vv in v['whole_bout']['pacing'])
        r=read(evidence,f'flow-{mode}/validation.json',common)
        assert r['all_campaign_routes'] and r['fights']==list(range(14)) and r['training']==[22,23]
        assert r['ending']==list(range(27,39)) and r['title_return'] and r['result_types']==[15,16,17]
    r=read(evidence,'native-campaign/validation.json',common);assert r['all_opponents'] and len(r['cases'])==14 and not r['ram_injection']
    for case in r['cases']:
        path=ROOT/case['report'];assert sha(path.read_bytes())==case['sha256'] and case['native_pixels_exact']
    r=read(evidence,'training-row-validation.json',[22,23]);assert r['complete_reference_frames']==160 and r['front_buffer_never_written']
    r=read(evidence,'mac-validation.json',[]);assert r['cases']==3399 and r['row_cycles']==77 and elf in r['elf_sha256'].values()
    r=read(evidence,'palette-window-validation.json',[]);assert r['program_sha256']==sha(program) and r['publication_bound']<r['available_cycles']
    r=read(evidence,'timing-protection-validation.json',[])
    assert elf in r['elf_sha256'].values() and r['no_relax_binary_exact'] and r['sequential_spi_call_latency_preserved']
    r=read(base,'asset-repair-validation.json')
    assert len(r['refill_profiles'])==14 and r['native_victory_rows']==331 and r['victory_row_cycles']==77
    assert r['movie_refill_cases']==42
    for name,expected in r['source_sha256'].items():assert sha((ROOT/name).read_bytes())==expected
    assert {(v['match'],v['round']) for v in r['music_cases']}=={(m,n) for m in range(14) for n in (1,2,3)}
    assert all(v['continuation_fields']==1200 for v in r['music_cases'])
    r=read(base,'music-handoff/validation.json');assert not r['ram_injection']
    assert r['observations'][0]['base']!=24576 and r['observations'][-1]['base']==24576
    assert r['observations'][-1]['position']>256
    r=read(base,'exhaustion-m00/observation.json')
    assert r['recovered'] and r['core_checkpoint_injected'] and not r['spi_ram_injection']
    r=read(base,'opponent-extension-validation.json')
    assert len(r['cases'])==11 and all(v['fight_pixels_exact'] for v in r['cases'])
    assert r['previous_port_renderer_comparison'] and not r['original_nes_raster_comparison']
    assert r['core_checkpoint_injected'] and not r['spi_ram_injection']
    assert r['reference_cartridge_sha256']==sha((ROOT/'default/training-runtime/PUNCHOUT.UZE').read_bytes())
    assert r['reference_elf_sha256']==sha((ROOT/'default/training-runtime/Playable.elf').read_bytes())
    for name,expected in r['source_sha256'].items():assert sha((ROOT/name).read_bytes())==expected
    r=read(base,'dodge-input-validation.json')
    assert r['capacity']==131072 and r['controller_only'] and not r['ram_injection'] and r['grace_updates']==0
    assert r['original_rom_oracle'] and not r['animation_pixel_comparison']
    assert r['original_rom_sha256']==sha((ROOT/'assets/punchout.nes').read_bytes())
    assert len(r['cases'])==11 and all(v['passed'] for v in r['cases'])
    assert r['publication_pacing_exact']
    for case in r['cases']:
        assert sha((ROOT/case['report']).read_bytes())==case['report_sha256']
        assert sha((ROOT/case['oracle']).read_bytes())==case['oracle_sha256']
        assert sha((ROOT/case['inputs']).read_bytes())==case['inputs_sha256']
    for key in ('native_defense_report',):
        proof=ROOT/r[key]['path'];assert sha(proof.read_bytes())==r[key]['sha256']
        assert json.loads(proof.read_text())['passed']
    for name,expected in r['source_sha256'].items():assert sha((ROOT/name).read_bytes())==expected
    report=dict(passed=True,capacity=131072,complete_campaign_content=True,compiled_entry_fixture=False,
        cartridge_sha256=sha(cart),elf_sha256=elf,program_sha256=sha(program),flash_bytes=len(program),flash_free=61440-len(program),
        cartridge_bytes=len(cart),single_padded_uze=True,packrom_dependency=True,runtime_sidecars_required=False,eeprom_code=False,
        first_entrances=14,round_returns=28,sd_timing_modes=['normal','slow'],native_opening_fights=14,all_punch_types=True,
        sandman_round_two_field=469,campaign_routing=True,training_scenes=2,ending_cards=12,rebuild_cartridge_exact=True,
        emulator_verified=True,physical_console_tested=False,controller_only_campaign_wins_tested=False,
        fixes_verified=['exhaustion_refill','entrance_music_continuation','victory_feet'],
        dodge_input_grace_updates=0,defense_controls_match_original_rom=True,defense_animation_matches_original_rom=False,
        unresolved_reports=['Joe/Kaiser fully extended fist: not reproduced; no punch-art fix claimed',
            'Mac lateral dodge animation uses a fixed pose instead of the original ROM pose sequence'],
        checkpoint_scope='Round returns inject between-round core state; campaign routing injects win outcomes and result ages. SPI RAM and ROM are never injected in these campaign tests.',
        component_evidence=dict(source_cartridge_sha256=proof_sha,identical_elf=True,resource_sha256=used),
        host_replays=host,reports=reports,source_sha256=sha(Path(__file__).read_bytes()))
    target.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('reports','component_evidence','host_replays')},indent=2))

if __name__=='__main__':main()
