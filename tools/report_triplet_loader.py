"""Bind the self-loaded direct-fight proof without promoting a game release."""
import hashlib,json,re,subprocess
from pathlib import Path
from PIL import Image
from avr_tools import tool
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-loader'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    build=json.loads((OUT/'build.json').read_text());assert build['passed'] and not build['complete_game']
    cartridge=(OUT/'PUNCHOUT.UZE').read_bytes();assert cartridge[0x199]==2 and cartridge[61952:61956]==b'PFB1'
    assert build['cartridge_sha256']==sha(OUT/'PUNCHOUT.UZE') and build['elf_sha256']==sha(OUT/'Playable.elf')
    assert build['single_padded_uze'] and build['packrom_dependency'] and len(cartridge)%512==0
    assert build['flash']<=61440 and build['flash_free']==61440-build['flash']
    for group in ('source_sha256','object_sha256'):
        for name,value in build[group].items():assert value==sha(ROOT/name),name
    assert len(build['images'])==14
    for entry in build['images']:
        image=resource(cartridge,entry['match']);assert len(image)==131072
        assert hashlib.sha256(image).hexdigest()==entry['sha256']==sha(OUT/f"images/fight-{entry['match']:02}.bin")
        assert entry['source_sha256']==sha(ROOT/f"build/128k-triplet-seeded/fight-{entry['match']:02}.bin")
    proofs=[]
    for preset in ('normal','slow'):
        r=json.loads((OUT/preset/'validation.json').read_text());assert r['passed'] and r['capacity']==131072 and not r['ram_injection']
        assert r['cartridge_sha256']==build['cartridge_sha256'] and r['elf_sha256']==build['elf_sha256']
        assert r['source_sha256']==sha(ROOT/'tools/test_triplet_loader.py')
        assert r['bout']==dict(updates=1196,missed_fields=0,max_gap=1,phase=4)
        assert r['stack_guard_at_least']>=91 and r['single_uze_in_sd_root']
        assert sorted(p.name for p in (OUT/preset/'sd').iterdir())==['PUNCHOUT.UZE']
        assert r['sd_status']['model']['preset']==(1 if preset=='slow' else 2)
        assert Image.open(OUT/preset/'first-fight.png').convert('RGB').getbbox() is not None
        if preset=='normal':assert r['physical_punches'] and {x['match'] for x in r['loads']}==set(range(14))
        proofs.append(r)
    pixels=json.loads((OUT/'frame-comparison/validation.json').read_text())
    assert pixels['passed'] and not pixels['loader_ram_injection'] and pixels['exact_native_renderer_pixels']
    assert pixels['loader_cartridge_sha256']==build['cartridge_sha256']
    assert pixels['source_sha256']==sha(ROOT/'tools/compare_triplet_loader_frame.py')
    for variant in ('loader','native'):
        p=OUT/f'frame-comparison/{variant}/first-fight.png'
        assert hashlib.sha256(Image.open(p).convert('RGB').tobytes()).hexdigest()==pixels['rgb_sha256']
    bouts=json.loads((OUT/'stall-capture/validation.json').read_text())
    assert bouts['capture_complete'] and bouts['capacity']==131072 and not bouts['ram_injection']
    assert bouts['cartridge_sha256']==build['cartridge_sha256'] and bouts['elf_sha256']==build['elf_sha256']
    assert bouts['source_sha256']==sha(ROOT/'tools/capture_triplet_loader_stalls.py')
    assert len(bouts['cases'])==14 and {r['match'] for r in bouts['cases']}==set(range(14))
    assert all(r['phase']==4 for r in bouts['cases'])
    bout_misses=sum(r['missed_fields'] for r in bouts['cases'])
    sections=subprocess.check_output([tool('avr-objdump'),'-h',str(OUT/'Playable.elf')],text=True)
    assert not any(int(m[1],16) for m in re.finditer(r'\s\.eeprom\s+([\da-fA-F]+)',sections))
    nm=subprocess.check_output([tool('avr-nm'),str(OUT/'Playable.elf')],text=True)
    assert all(line.split()[-1] in ('__EEPROM_REGION_LENGTH__','__eeprom_end') for line in nm.splitlines() if 'eeprom' in line.lower())
    _,symbols=load(OUT/'Playable.elf');assert symbols['__bss_end']<=symbols['po_storage']
    assert sha(ROOT/'default/PUNCHOUT.UZE')=='fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1'
    report=dict(passed=True,status='self-loaded direct-fight development build',entire_game_playable=False,
        original_scene_flow_verified=False,field_469_handoff_verified=False,campaign_verified=False,
        capacity=131072,ram_injection_required=False,single_padded_uze=True,runtime_sidecars_required=False,
        fight_assets=14,controller_selected_opponents=14,physical_punches_verified=True,
        normal_and_slow_boot=True,neutral_bout_updates=1196,neutral_bout_missed_fields=0,
        complete_roster_bouts=14,roster_bout_updates=sum(r['updates'] for r in bouts['cases']),
        roster_bout_missed_fields=bout_misses,scripted_roster_bouts_single_field=bout_misses==0,
        don_flamenco_physical_counterpunch_inputs=True,
        exact_native_renderer_capture_pixels=pixels['pixels'],hud_codes_shared_with_reference=True,
        stack_guard_at_least=min(r['stack_guard_at_least'] for r in proofs),no_eeprom_allocated_or_routines=True,
        flash=build['flash'],flash_free=build['flash_free'],cartridge_bytes=len(cartridge),
        cartridge_sha256=build['cartridge_sha256'],elf_sha256=build['elf_sha256'],shipping_cartridge_unchanged=True,
        remaining_gates=['Original menus, training, profiles, results and credits flow.',
            'Original intro memory phases and field-469 round-two handoff.',
            'All-round and whole-campaign gameplay with native per-update state/graphics comparison.',
            'Complete-bout pacing for other opponents and physical input branches.',
            'Fit the complete runtime/UI in the 60 KiB program region before release.'])
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
