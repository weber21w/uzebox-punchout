#!/usr/bin/env python3
"""Replay preserved native fuzz inputs through full and packed-RAM host builds."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--campaign',type=Path,nargs='+',required=True)
    p.add_argument('--packed',type=Path,default=ROOT/'build/native-mac-packed-probe');a=p.parse_args()
    retained=tuple(x for x in (*range(0x100),*range(0x300,0x400),*range(0x4D0,0x600),0x410) if x!=0x62)
    cases=[];first=None;updates=0
    for folder in a.campaign:
        manifest=json.loads((folder/'validation.json').read_text());assert manifest['passed']
        for case in manifest['cases']:
            entry=folder/case['entry_file'];buttons=(folder/case['input_file']).read_bytes()
            count=case['compared_updates'];buttons=buttons[:count]
            assert hashlib.sha256(entry.read_bytes()).hexdigest()==case['entry_sha256']
            exe='invincible.exe' if case['invincible'] else 'mortal.exe'
            expected=subprocess.check_output([str((folder/exe).resolve()),str(case['match']),str(entry.resolve())],input=buttons)
            actual=subprocess.check_output([str((a.packed/exe).resolve()),str(case['match']),str(entry.resolve())],input=buttons)
            assert len(actual)==len(expected)==len(buttons)*2048
            diff=None
            for tick in range(len(buttons)):
                offset=tick*2048
                mismatch=[address for address in retained if expected[offset+address]!=actual[offset+address]]
                if mismatch:
                    diff=dict(update=tick+1,fields={f'{x:03x}':dict(full=expected[offset+x],packed=actual[offset+x]) for x in mismatch});break
                updates+=1
            item=dict(case=case['case'],match=case['match'],updates=count,first_difference=diff);cases.append(item)
            print(case['case'],diff,flush=True)
            if diff and first is None:first=item
    report=dict(passed=first is None,diagnostic_only=True,avr_verified=False,compared_addresses=list(retained),
        alias_excluded=0x62,matching_updates=updates,cases=cases,
        packed_build=json.loads((a.packed/'build.json').read_text()))
    (a.packed/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS' if report['passed'] else 'FAIL',len(cases),'cases;',updates,'retained-RAM updates')
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
