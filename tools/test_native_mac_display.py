#!/usr/bin/env python3
"""Verify committed pose/scroll against the preserved ROM-validated traces.

The oracle uses the previous original queue, including the original entry,
so sampling the new script pose a field too early fails this comparison.
Retained gameplay RAM is also compared with the preserved full-RAM binaries.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RETAINED=tuple(x for x in (*range(0x100),*range(0x300,0x400),*range(0x4d0,0x600),0x410) if x!=0x62)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--campaign',type=Path,nargs='+',required=True)
    p.add_argument('--packed',type=Path,required=True);a=p.parse_args()
    cases=[];updates=0;first=None
    for folder in a.campaign:
        manifest=json.loads((folder/'validation.json').read_text());assert manifest['passed']
        for case in manifest['cases']:
            path=folder/case['entry_file'];entry=path.read_bytes()
            assert hashlib.sha256(entry).hexdigest()==case['entry_sha256']
            buttons=(folder/case['input_file']).read_bytes()
            assert hashlib.sha256(buttons).hexdigest()==case['input_sha256']
            buttons=buttons[:case['compared_updates']]
            exe='invincible.exe' if case['invincible'] else 'mortal.exe'
            expected=subprocess.check_output([str((folder/exe).resolve()),str(case['match']),str(path.resolve())],input=buttons)
            actual=subprocess.check_output([str((a.packed/exe).resolve()),str(case['match']),str(path.resolve()),'display'],input=buttons)
            assert len(expected)==len(buttons)*2048 and len(actual)==len(buttons)*2051
            previous=entry;pose=84;diff=None
            for i in range(len(buttons)):
                old=expected[i*2048:(i+1)*2048];new=actual[i*2051:(i+1)*2051]
                queued=int(bool(previous[0x60]) and not previous[0x60]&128)
                if queued:pose=previous[0x61]
                display=bytes((pose,queued,previous[0x15]))
                bad=[x for x in RETAINED if old[x]!=new[x]]
                if bad or new[2048:]!=display:
                    diff=dict(update=i+1,ram={f'{x:03x}':dict(golden=old[x],packed=new[x]) for x in bad},
                        display=dict(expected=list(display),actual=list(new[2048:])))
                    break
                updates+=1;previous=old
            item=dict(case=case['case'],updates=len(buttons),first_difference=diff);cases.append(item)
            if diff and first is None:first=item
            print(case['case'],diff,flush=True)
    report=dict(passed=first is None,component_only=True,avr_verified=False,
        matching_updates=updates,cases=cases,oracle='Prior original-ROM-validated queue/scroll; original entry at first field',
        build=json.loads((a.packed/'build.json').read_text()))
    (a.packed/'display-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS' if report['passed'] else 'FAIL',len(cases),'cases;',updates,'gameplay and committed-display updates')
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
