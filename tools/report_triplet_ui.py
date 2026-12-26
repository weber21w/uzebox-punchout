"""Bind the original-UI smoke proofs without declaring campaign completion."""
import hashlib,json,re,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-ui-budget'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    package=json.loads((OUT/'package.json').read_text());budget=json.loads((OUT/'budget.json').read_text())
    assert package['packaged'] and not package['complete_game'] and package['capacity']==131072
    assert package['elf_sha256']==budget['elf_sha256']==sha(OUT/'Playable.elf')
    assert package['cartridge_sha256']==sha(OUT/'PUNCHOUT.UZE')
    assert package['flash']==budget['flash']<=61440 and budget['flash_fits']
    assert package['single_padded_uze'] and package['packrom_dependency'] and not package['runtime_sidecars_required']
    for group in ('source_sha256','object_sha256'):
        for name,value in package[group].items():assert value==sha(ROOT/name),name
    cartridge=(OUT/'PUNCHOUT.UZE').read_bytes();assert len(cartridge)%512==0 and cartridge[0x199]==2
    assert len(package['images'])==14
    for image in package['images']:
        assert image['source_sha256']==sha(ROOT/f"build/128k-triplet-seeded/fight-{image['match']:02}.bin")
        assert image['sha256']==hashlib.sha256(resource(cartridge,image['match'])).hexdigest()
    mac=json.loads((OUT/'mac-validation.json').read_text())
    assert mac['passed'] and mac['rows']==1133 and mac['cases']==3399 and mac['row_cycles']==77
    for group in ('source_sha256','elf_sha256'):
        for name,value in mac[group].items():assert value==sha(ROOT/name),name
    proofs=[]
    for name in ('normal','slow','intro','bout'):
        r=json.loads((OUT/name/'validation.json').read_text());assert r['passed'] and r['capacity']==131072 and not r['ram_injection']
        assert r['source_sha256']==sha(ROOT/'tools/test_triplet_ui_boot.py')
        assert r['cartridge_sha256']==package['cartridge_sha256'] and r['original_title_controls']
        assert r['slow']==(name=='slow') and r['first_round_intro_completed']==(name=='intro')
        assert r['fight_to_result_scene_completed']==(name=='bout')
        assert r['stack_guard_at_least']>=32
        assert sorted(p.name for p in (OUT/name/'sd').iterdir())==['PUNCHOUT.UZE']
        proofs.append(r)
    _,symbols=load(OUT/'Playable.elf');assert symbols['__bss_end']<=symbols['po_storage']
    sections=subprocess.check_output([tool('avr-objdump'),'-h',str(OUT/'Playable.elf')],text=True)
    assert not any(int(m[1],16) for m in re.finditer(r'\s\.eeprom\s+([\da-fA-F]+)',sections))
    nm=subprocess.check_output([tool('avr-nm'),str(OUT/'Playable.elf')],text=True)
    assert all(line.split()[-1] in ('__EEPROM_REGION_LENGTH__','__eeprom_end') for line in nm.splitlines() if 'eeprom' in line.lower())
    assert sha(ROOT/'default/PUNCHOUT.UZE')=='fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1'
    report=dict(passed=True,status='original-UI development build',complete_game=False,capacity=131072,
        original_title_controls_verified=True,normal_and_slow_boot=True,
        first_round_profile_and_intro_to_gameplay=True,physical_punches_verified=True,
        complete_sandman_fight_to_results=True,
        native_mac_rows=1133,native_mac_cases=3399,mac_slot_cycles=77,mac_flash_bytes_saved=budget['mac_compaction']['bytes_saved'],
        flash=package['flash'],flash_free=package['flash_free'],stack_guard_at_least=min(r['stack_guard_at_least'] for r in proofs),
        single_padded_uze=True,runtime_sidecars_required=False,ram_injection_required=False,no_eeprom_allocated_or_routines=True,
        cartridge_sha256=package['cartridge_sha256'],elf_sha256=package['elf_sha256'],shipping_cartridge_unchanged=True,
        field_469_handoff_verified=False,campaign_verified=False,whole_bout_pacing_verified=False,
        remaining_gates=['Entrance/fight memory overlap and original field-469 round-two handoff.',
            'Remove the blocking raw fight reload after entrances.',
            'Buffered round-two/three HUD and scene/fight residency.',
            'Full UI bout pacing, all rounds, results, training, credits and campaign traversal.'])
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
