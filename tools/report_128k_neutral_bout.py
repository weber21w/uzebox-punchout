"""Validate the scoped neutral-bout evidence and deliver one padded UZE."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import zlib
from avr_tools import tool


def runtime_summary(r,updates,fixtures):
    assert r['neutral_bout_complete'] and r['last_verified_update']==updates
    assert r['early_core_states_matched']+r['idle_core_states_matched']==updates
    assert r['early_hud_frames_matched']+r['idle_hud_frames_matched']==updates-1
    assert r['live_crowd_updates_matched']==r['idle_mac_frames_matched']==updates-10
    assert r['idle_raster_rows_checked']==(updates-10)*152 and r['crowd_composition_cases_matched']==fixtures
    assert r['untouched_stack_guard_bytes']>=16
    assert r['handoff_field']==r['first_fight_raster_field']==r['first_fight_raster_completed_field']==469
    assert r['commits']==r['exact_buffer_and_palette_checkpoints']==116 and not r['late_commits']
    assert r['idle_publication_cadence']==dict(first_update=10,last_update=updates,one_field_intervals=updates-9,missed_fields=0)
    return dict(sd_preset=r['sd_preset'],updates=updates,display_fields=updates,missed_fields=0,
        core_states=updates,hud_frames=updates-1,opponent_rows=(updates-10)*152,
        mac_frames=updates-10,live_crowd_frames=updates-10,crowd_fixtures=fixtures,
        cold_fixture_max_fields=max(r['crowd_composition_fields']),
        untouched_stack_guard_bytes=r['untouched_stack_guard_bytes'])


def main():
    root=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,default=root/'build/128k-current')
    p.add_argument('--defensive-inputs',action='store_true',help='validate the defensive build and four full physical-input bouts')
    p.add_argument('--punching',action='store_true',help='validate shared crowd data and the complete early left-body-punch replay')
    args=p.parse_args();base=args.base
    if args.punching:args.defensive_inputs=True
    build=base/('punching' if args.punching else 'defensive-mac' if args.defensive_inputs else 'neutral-bout')
    slow=base/('punching-slow' if args.punching else 'defensive-mac-slow' if args.defensive_inputs else 'neutral-bout-slow')
    fixtures=270 if args.punching else 240
    image=(build/'PORASTER.UZE').read_bytes();digest=hashlib.sha256(image).hexdigest()
    elf=hashlib.sha256((build/'Playable.elf').read_bytes()).hexdigest()
    size=struct.unpack_from('<I',image,8)[0];dependency=struct.unpack_from('<I',image,0x195)[0]
    assert size<=61440 and image[0x199]==2 and len(image)==61952+dependency and dependency%512==0
    assert zlib.crc32(image[512:512+size])==struct.unpack_from('<I',image,334)[0]
    assert image[512+size:61952]==bytes([255])*(61440-size),'Invalid packrom program padding'
    symbols=[line.split() for line in (build/'symbols.txt').read_text().splitlines()]
    # The linker defines empty EEPROM-region boundary symbols even when no
    # EEPROM code or data exists. Reject allocated objects and code only.
    assert not any(len(p)>=3 and p[-2] in 'TtWwBbDdRr' and 'eeprom' in p[-1].lower() for p in symbols),'EEPROM code/data is linked'
    assert (slow/'PORASTER.UZE').read_bytes()==image
    runs=[]
    for folder in (build,slow):
        assert not (folder/'frames.dat').exists() and not (folder/'probe-failure.json').exists()
        r=json.loads((folder/'stream-timing.json').read_text())
        assert r['diagnostic_sha256']==digest
        summary=runtime_summary(r,979,fixtures)
        audit_path=base/(folder.name+'-pacing.json')
        subprocess.run(['python3','-B',str(root/'tools/audit_128k_bout_pacing.py'),
            '--reference',str(base/'sandman-aligned-bout-reference'),'--compact',str(folder),
            '--output',str(audit_path),'--require-complete'],check=True,stdout=subprocess.DEVNULL)
        runs.append(summary)
    checks=('palette-decode-validation.json','compact-encoder-validation.json',
            'compact-blend-validation.json','mac-relocation-validation.json',
            'fall-mac-validation.json','mac-delay-validation.json','crowd-cache-validation.json',
            'neutral-records-validation.json','literal-fight-validation.json')
    if args.defensive_inputs:
        checks=checks[:-1]+('vm-selector-validation.json','defensive-mac-validation.json')
    if args.punching:checks+=('punching-assets-validation.json',)
    for name in checks:
        r=json.loads((build/name).read_text());assert r['passed'],name
        if 'cartridge_sha256' in r:assert r['cartridge_sha256']==digest,('Stale cartridge check',name)
        if 'linked_elf_sha256' in r:assert r['linked_elf_sha256']==elf,('Stale ELF check',name)
    sizes=subprocess.check_output([tool('avr-size'),str(build/'Playable.elf')],text=True).splitlines()[1].split()
    text,data,bss=map(int,sizes[:3]);assert text+data==size
    input_runs=[]
    if args.defensive_inputs:
        from capture_sandman_input_cases import CASES,SCRIPTS
        prefix='punching-input' if args.punching else 'defensive-input'
        for name,events,suffix in ((n,e,s) for n,e in (SCRIPTS if args.punching else CASES).items() for s in ('','-slow')):
            path=base/f'{prefix}-{name}{suffix}.json'
            r=json.loads(path.read_text())
            ref=base/'defensive-references'/name
            trace=json.loads((ref/'pose-trace.json').read_text());updates=len(trace)
            if args.punching:
                from punching_assets import annotate_lifetimes
                annotate_lifetimes(r,trace)
                path.write_text(json.dumps(r,indent=2)+'\n')
            assert r['sd_preset']==('SLOW' if suffix else 'emulator default')
            assert r['diagnostic_sha256']==digest
            runtime_summary(r,updates,fixtures)
            assert r['input_script']==[dict(tick=t,mask=m) for t,m in events]
            assert r['untouched_stack_guard_bytes']>=16 and not r['late_commits']
            assert r['first_fight_raster_field']==r['handoff_field']==469
            assert r['defensive_mac_bytes_ready_at_handoff']==r['defensive_mac_bytes_preserved_after_cache']==1094
            assert json.loads((ref/'input-script.json').read_text())==r['input_script']
            poses=sorted({p['mac'] for p in trace if p['mac'] in (1,5,6,7,12,23,25,82,83,84,95)})
            required={'left':5,'right':6,'guard':83,'duck':7,'body':12}[name];assert required in poses
            if args.punching:
                assert r['punching']['cache_bytes']==10240 and r['punch_assets_checked_field']==65
                if name=='body':assert r['first_player_punch_field']==22 and r['first_reaction8_field']==34
            subprocess.run(['python3','-B',str(root/'tools/audit_128k_bout_pacing.py'),
                '--reference',str(ref),'--compact',str(build),
                '--timing-report',str(path),
                '--output',str(base/f'{prefix}-{name}{suffix}-pacing.json'),
                '--require-complete'],check=True,stdout=subprocess.DEVNULL)
            input_runs.append(dict(case=name,sd_preset=r['sd_preset'],updates=updates,missed_fields=0,
                native_defensive_mac_poses=poses,untouched_stack_guard_bytes=r['untouched_stack_guard_bytes'],
                reference_sha256={f:hashlib.sha256((ref/f).read_bytes()).hexdigest() for f in ('input-script.json','pre-update.bin','core-trace.bin','hud-trace.bin','pose-trace.json')}))
    raster_checks=[]
    if args.punching:
        for folder in (base/'punching-body',base/'punching-input-slow'):
            r=json.loads((folder/'punch-frame-validation.json').read_text())
            assert r['passed'] and r['exact_raster_match'] and r['cartridge_sha256']==digest
            raster_checks.append(r)
    delivery=base/('punching-delivery/PORASTER.UZE' if args.punching else 'defensive-delivery/PORASTER.UZE' if args.defensive_inputs else 'PUNCHOUT-128K-SANDMAN-DIAGNOSTIC.UZE')
    delivery.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(build/'PORASTER.UZE',delivery)
    delivery_boot=None
    if args.defensive_inputs:
        subprocess.run(['python3','-B',str(root/'tools/verify_128k_delivery.py'),
                        '--image',str(delivery),'--build',str(build),
                        '--out',str(base/('punching-delivery-validation.json' if args.punching else 'defensive-delivery-validation.json'))],check=True,stdout=subprocess.DEVNULL)
        delivery_boot=json.loads((base/('punching-delivery-validation.json' if args.punching else 'defensive-delivery-validation.json')).read_text())
        assert delivery_boot['passed'] and delivery_boot['cartridge_sha256']==digest
    source_files=('src/PlayablePackedFight.inc','tools/probe_128k_handoff_stream.py',
        'tools/probe_128k_timed_returns.py','tools/probe_128k_live_crowd.py','tools/compact_crowd_cache.py',
        'tools/neutral_bout_assets.py','tools/mac_row_compiler.py','tools/probe_128k_round_scanout.py')
    if args.defensive_inputs:source_files+=('tools/defensive_mac_assets.py','tools/fight_input_script.py','tools/pose_avr_test_cpu.py')
    if args.punching:source_files+=('tools/punching_assets.py',)
    report=dict(passed=True,scope=('Sandman round two, neutral, four early defensive sequences and one early left-body punch through fight-over' if args.punching else 'Sandman round two, neutral and four early defensive sequences through fight-over' if args.defensive_inputs else 'Sandman round two, aligned neutral input through fight-over')+'; not a complete playable game release',
        shipping_release_unchanged_sha256=hashlib.sha256((root/'default/PUNCHOUT.UZE').read_bytes()).hexdigest(),
        cartridge_sha256=digest,linked_elf_sha256=elf,delivery_file=str(delivery.relative_to(base)),
        single_padded_uze=True,runtime_sidecars_required=False,spi_capacity=131072,
        file_bytes=len(image),program_bytes=size,flash_free=61440-size,data_bytes=data,bss_bytes=bss,
        dependency_bytes=dependency,handoff_field=469,reference_stall_updates_eliminated=[499,503,510,513,515,519,522,529],
        runs=runs,component_checks=list(checks),
        source_sha256={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in source_files})
    if args.defensive_inputs:report['physical_input_runs']=input_runs
    if args.defensive_inputs:
        assert 'FS_Find(&fs,0x504f,0x5241,0x5354,0x4552,0x555a,0x4500)' in (build/'Playable.c').read_text()
        report.update(required_sd_filename='PORASTER.UZE',direct_selector=True,vm_only_packed_reader=True,
            input_polling='sample physical pad before waiting for the next field',
            defensive_descriptor_address=94261,defensive_descriptor_bytes=1094)
        report['single_file_boot']=delivery_boot
    if args.punching:
        report.update(reclaimed_spi_bytes=3584,shared_cache_bytes=10240,shared_cache_unique_strips=21,
            punch_reaction_raster_checks=raster_checks,opening_state_moved_to_payload_bytes=1172)
    (base/('punching-validation.json' if args.punching else 'defensive-mac-validation.json' if args.defensive_inputs else 'neutral-bout-validation.json')).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
