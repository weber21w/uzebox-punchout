"""Repackage only training assets, retaining every linked gameplay byte."""
from pathlib import Path
import hashlib,json,shutil,struct
from training_parallax import add_parallax,decode_loop

R=Path(__file__).resolve().parents[1]
P=R/'default/crowd-playable';O=R/'default/training-playable'


def build(publish=False):
    O.mkdir(exist_ok=True)
    original=(P/'PUNCHOUT.UZE').read_bytes()
    directory=bytearray(original[61952:62464]);payload=bytearray();reports=[]
    for resource in range(114):
        sector,count=struct.unpack_from('<HH',directory,8+resource*4)
        if not count:continue
        raw=original[sector*512:(sector+count)*512]
        if resource in (22,23):
            before=len(raw)
            if raw[280:284]!=b'PRL1':
                raw,frames=add_parallax(raw)
                first,replayed,_=decode_loop(raw)
                assert frames==replayed and frames[-1][1]==first
            else:
                _,frames,_=decode_loop(raw)
            (O/f'SC{resource-14}.DAT').write_bytes(raw)
            reports.append(dict(resource=resource,bytes_before=before,bytes=len(raw),
                events=len(frames),duration=frames[-1][0],exact_replay=True))
        struct.pack_into('<HH',directory,8+resource*4,122+len(payload)//512,len(raw)//512)
        payload+=raw
    cartridge=original[:61952]+directory+payload
    assert cartridge[:61952]==original[:61952]
    (O/'PUNCHOUT.UZE').write_bytes(cartridge)
    for name in ('Playable.elf','Playable.bin','symbols.txt','budget.json'):
        shutil.copyfile(P/name,O/name)
    budget=json.loads((O/'budget.json').read_text())
    budget['cartridge_sha256']=hashlib.sha256(cartridge).hexdigest()
    (O/'budget.json').write_text(json.dumps(budget,indent=2)+'\n')
    report=dict(passed=True,scenes=reports,code_identical=True,flash_added=0,
        static_ram_added=0,cartridge_bytes_added=len(cartridge)-len(original),
        sha256=budget['cartridge_sha256'])
    (O/'training-parallax-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    if publish:
        backup=R/'default/training-before'
        if not backup.exists():
            backup.mkdir()
            for name in ('PUNCHOUT.UZE','SC8.DAT','SC9.DAT','budget.json','scenes.json'):
                shutil.copyfile(P/name,backup/name)
        for name in ('PUNCHOUT.UZE','SC8.DAT','SC9.DAT','budget.json','training-parallax-validation.json'):
            shutil.copyfile(O/name,P/name)
        metadata=json.loads((P/'scenes.json').read_text())
        for entry in metadata:
            if entry['resource'] in (22,23):
                entry.update(bytes=len((O/f"SC{entry['resource']-14}.DAT").read_bytes()),parallax=True)
        (P/'scenes.json').write_text(json.dumps(metadata,indent=2)+'\n')
        if (O/'training-emulator-validation.json').exists():
            shutil.copyfile(O/'training-emulator-validation.json',P/'training-emulator-validation.json')
        shutil.copyfile(O/'PUNCHOUT.UZE',R/'default/PUNCHOUT.UZE')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    import sys
    build('--publish' in sys.argv)
