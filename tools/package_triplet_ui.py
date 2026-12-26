"""Package the experimental original-UI runtime as one padded cartridge.

This does not assert playable campaign flow or the original round handoff.
"""
import hashlib,json,re,struct,subprocess,tempfile
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-ui-budget';SOURCE=ROOT/'default/training-runtime'


def main():
    budget=json.loads((OUT/'budget.json').read_text());assert budget['flash_fits'] and budget['mac_compaction']
    assert budget['elf_sha256']==hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest()
    _,symbols=load(OUT/'Playable.elf');payload=bytearray((ROOT/'default/PUNCHOUT.UZE').read_bytes()[61952:])
    rows=json.loads((SOURCE/'mac-descriptors.json').read_text());metadata=json.loads((SOURCE/'mac-animation.json').read_text())['poses']
    images=[];folder=OUT/'images';folder.mkdir(exist_ok=True)
    for match in range(14):
        raw=(ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin').read_bytes();image=bytearray(raw);first=len(metadata)*4
        for i,(row,_) in enumerate(rows):
            address=symbols['po_mac_row_'+str(row)]//2
            image[first+i]=address&255;image[first+len(rows)+i]=address>>8
        sector=(61952+len(payload))//512;assert sector+256<=65535
        struct.pack_into('<HH',payload,8+match*4,sector,256);payload+=image
        (folder/f'fight-{match:02}.bin').write_bytes(image)
        images.append(dict(match=match,sha256=hashlib.sha256(image).hexdigest(),source_sha256=hashlib.sha256(raw).hexdigest()))
    subprocess.run([tool('avr-objcopy'),'-O','ihex','-R','.eeprom',str(OUT/'Playable.elf'),str(OUT/'Playable.hex')],check=True)
    with tempfile.TemporaryDirectory(dir=OUT) as temporary:
        staging=Path(temporary);(staging/'assets.dat').write_bytes(payload)
        (staging/'gameinfo.properties').write_text('name=PunchOut 128K UI development\nyear=2026\nspiram=2\ndependency=assets.dat\n')
        subprocess.run([str(ROOT.parents[1]/'bin/packrom'),str(OUT/'Playable.hex'),'PUNCHOUT.UZE','gameinfo.properties'],cwd=staging,check=True)
        (staging/'PUNCHOUT.UZE').replace(OUT/'PUNCHOUT.UZE')
    cartridge=(OUT/'PUNCHOUT.UZE').read_bytes();assert cartridge[0x199]==2 and len(cartridge)%512==0 and cartridge[61952:]==payload
    for image in images:assert hashlib.sha256(resource(cartridge,image['match'])).hexdigest()==image['sha256']
    objects=[Path(p) for p in re.findall(r'^LOAD ([^\n]+\.o)$',(OUT/'Playable.map').read_text(),re.M)]
    objects=[p for p in objects if p.is_file() and p.is_relative_to(ROOT)]
    report=dict(packaged=True,runtime_verified=False,complete_game=False,field_469_handoff_verified=False,
        single_padded_uze=True,packrom_dependency=True,runtime_sidecars_required=False,capacity=131072,
        flash=budget['flash'],flash_free=61440-budget['flash'],images=images,cartridge_bytes=len(cartridge),
        elf_sha256=budget['elf_sha256'],cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/measure_triplet_ui.py',ROOT/'tools/compact_triplet_mac.py',ROOT/'tools/mac_row_compiler.py',
             ROOT/'src/TripletFightLoad.inc',ROOT/'src/TripletPrepare.inc',ROOT/'src/TripletCrowdSeeds.inc',
             ROOT/'src/TripletCrowdSlots.inc',OUT/'Playable.c',OUT/'PlayableMode/mac_rows.inc')},
        object_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in objects})
    (OUT/'package.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('images','source_sha256')},indent=2))


if __name__=='__main__':main()
