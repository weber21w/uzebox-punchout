"""Promote the exact cartridge that passed row, scene, and fight checks."""
from pathlib import Path
import hashlib,json,shutil,struct,zipfile,zlib,sys

R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime';P=R/'default/crowd-playable'
digest=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()
cartridge=(O/'PUNCHOUT.UZE').read_bytes();rom_digest=hashlib.sha256(cartridge).hexdigest()
required=['training-row-validation.json','training-runtime-emulator-validation.json',
             'training-handoff-validation.json','crowd-validation.json','training-water-validation.json',
             'announcement-palette-validation.json','joe-fall-tko-validation.json','crowd-joe-fall-validation.json',
             'block-art-validation.json','uppercut-art-validation.json','contact-cleanup-validation.json',
             'controller-validation.json','controller-emulator-validation.json',
             'mac-publish-validation.json','compact-intro-assets-validation.json','crowd-exercise-validation.json',
             'crowd-bridge-validation.json','fade-map-validation.json','exhaustion-recovery-validation.json',
             'fight-ring-palette-validation.json','shared-spi-reader-validation.json',
             'shared-audio-emulator-validation.json']
if json.loads((O/'budget.json').read_text())['display_lines']==192:
    required.extend(('short-hud-validation.json','menu-input-validation.json','pause-menu-validation.json'))
storage_budget=json.loads((O/'budget.json').read_text())
if storage_budget.get('assembly_scene_reader'):required.append('scene-reader-validation.json')
if storage_budget.get('sector_resource_loader'):required.append('resource-loader-validation.json')
if storage_budget.get('complete_results'):
    required.extend(('results-validation.json','complete-results-emulator-validation.json',
                     'ending-assets-validation.json','ending-emulator-validation.json'))
if storage_budget.get('complete_round_returns'):
    required.extend(('round-return-assets-validation.json','round-return-emulator-validation.json',
                     'scene-fade-swap-validation.json'))
if storage_budget.get('resident_round_returns'):
    required.extend(('inflate-start-validation.json','round-return-pixels-emulator-validation.json'))
if storage_budget.get('assembly_palette_copy'):required.append('palette-copy-validation.json')
if storage_budget.get('assembly_hud_code_offset'):required.append('hud-assembly-validation.json')
if storage_budget.get('linked_layout_checks'):required.append('link-layout-validation.json')
for name in required:
    report=json.loads((O/name).read_text());assert report['passed'],name
    assert report.get('elf_sha256',report.get('linked_elf_sha256'))==digest,('stale ELF validation',name)
    assert report['cartridge_sha256']==rom_digest,('stale cartridge validation',name)
if storage_budget.get('complete_round_returns'):
    returns=json.loads((O/'round-return-emulator-validation.json').read_text())['returns']
    assert len(returns)==28 and {(r['match'],r['round']) for r in returns}=={(m,r) for m in range(14) for r in (2,3)},'Incomplete later-round roster validation'
    if storage_budget.get('resident_round_returns'):
        assert all(r['reload_sectors']==0 and r['static_fight_bytes_preserved'] for r in returns),'Resident handoff reloaded or overwrote fight data'
    if storage_budget.get('prepared_round_returns'):
        assert all(r['entry_lateness']==0 and r['handoff_vsyncs']==0 and r['crowd_buffers_prepared'] for r in returns),'Prepared return missed the native deadline or crossed a display field at handoff'
        pixels=json.loads((O/'round-return-pixels-emulator-validation.json').read_text())['cases']
        assert len(pixels)==6 and all(r['native_pixel_checkpoints']==3 and r['prepared_before_final_commit'] for r in pixels),'Missing final entrance-frame pixel checks'
if storage_budget.get('complete_results'):
    results=json.loads((O/'complete-results-emulator-validation.json').read_text())['cases']
    assert {r['result'] for r in results}=={15,16,17,18}
    ending=json.loads((O/'ending-emulator-validation.json').read_text())['pages']
    assert [r['resource'] for r in ending]==list(range(27,39)),'Incomplete ending validation'
size=struct.unpack_from('<I',cartridge,8)[0]
assert size<=61440 and zlib.crc32(cartridge[512:512+size])==struct.unpack_from('<I',cartridge,334)[0]
dependency_offset=512+61440
dependency_size=struct.unpack_from('<I',cartridge,0x195)[0]
assert dependency_size and dependency_size%512==0,'Missing or unaligned packrom dependency'
assert len(cartridge)==dependency_offset+dependency_size,'Truncated or oversized dependency'
assert cartridge[dependency_offset:dependency_offset+4]==b'PFB1','Missing fight resource directory'
budget=json.loads((O/'budget.json').read_text())
assert cartridge[0x199]*65536==budget['spi_capacity'],'Cartridge SPI RAM hint differs from build'
assert not budget.get('diagnostic_invincibility') and not budget.get('not_for_release'),'Diagnostic cartridges cannot replace the normal release'
assert budget['flash']==size and budget['cartridge_sha256']==rom_digest
if '--check-only' in sys.argv:
    print(json.dumps(dict(validated=True,checks=len(required),sha256=rom_digest,flash=size,flash_free=61440-size),indent=2))
    raise SystemExit(0)
backup=R/'default/training-runtime-before'
release=R/'default/PUNCHOUT.UZE'
previous=hashlib.sha256(release.read_bytes()).hexdigest()
if backup.exists():
    backup=R/f'default/release-before-{previous[:12]}'
# A previous disk-full failure can leave a partially created backup directory.
# A verified ZIP is the completion marker, regardless of partial loose files.
backup.mkdir(exist_ok=True)
archive=backup/'release-complete.zip'
if not archive.exists():
    assert hashlib.sha256((P/'PUNCHOUT.UZE').read_bytes()).hexdigest()==previous,'Finish or recover the interrupted promotion before making another snapshot'
    partial=backup/'release.partial.zip'
    with zipfile.ZipFile(partial,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as snapshot:
        for file in sorted(P.rglob('*')):
            if file.is_file():snapshot.write(file,file.relative_to(P).as_posix())
    with zipfile.ZipFile(partial) as snapshot:
        assert snapshot.testzip() is None,'Corrupt release snapshot'
        assert hashlib.sha256(snapshot.read('PUNCHOUT.UZE')).hexdigest()==previous
    partial.replace(archive)
with zipfile.ZipFile(archive) as snapshot:
    assert hashlib.sha256(snapshot.read('PUNCHOUT.UZE')).hexdigest()==previous,'Snapshot is for another release'
def copy_stream(source,destination):
    # CopyFile2 can expand NTFS-compressed output while preserving metadata.
    # Ordinary streamed writes retain compression and avoid copying identical
    # large generated files during a resumed promotion.
    if destination.exists() and destination.stat().st_size==source.stat().st_size:
        if hashlib.sha256(destination.read_bytes()).digest()==hashlib.sha256(source.read_bytes()).digest():return
    destination.parent.mkdir(parents=True,exist_ok=True)
    # Closing each bounded append lets NTFS compress it before reserving
    # space for the next block. A single long write can temporarily require
    # the full uncompressed size even when the completed file is much smaller.
    with source.open('rb') as incoming:
        with destination.open('wb'):pass
        while block:=incoming.read(256*1024):
            with destination.open('ab') as outgoing:outgoing.write(block)
    assert hashlib.sha256(destination.read_bytes()).digest()==hashlib.sha256(source.read_bytes()).digest(),destination
for file in sorted(O.rglob('*')):
    # Emulator screenshots are review evidence, not cartridge inputs. Keep
    # them in the validated staging directory instead of duplicating them.
    if file.is_file() and file.suffix.lower()!='.png':copy_stream(file,P/file.relative_to(O))
pending=R/'default/PUNCHOUT.publish-partial.UZE'
copy_stream(O/'PUNCHOUT.UZE',pending)
assert hashlib.sha256(pending.read_bytes()).hexdigest()==rom_digest
try:
    pending.replace(release)
except PermissionError:
    # Windows readers may allow writes but deny replacing an open file.
    # The complete previous release was verified in the ZIP above; retain
    # the verified pending cartridge as well until the write is checked.
    with release.open('r+b') as outgoing:
        assert outgoing.write(cartridge)==len(cartridge)
        outgoing.truncate()
    assert hashlib.sha256(release.read_bytes()).hexdigest()==rom_digest
    pending.unlink()
assert hashlib.sha256(release.read_bytes()).hexdigest()==rom_digest
assert hashlib.sha256((P/'PUNCHOUT.UZE').read_bytes()).hexdigest()==rom_digest
print(json.dumps(dict(published=True,sha256=rom_digest,flash=size,flash_free=61440-size,
    cartridge=str(R/'default/PUNCHOUT.UZE'),backup=str(backup)),indent=2))
