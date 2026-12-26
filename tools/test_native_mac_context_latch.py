#!/usr/bin/env python3
"""Compare packed native PPU context latches with ROM-validated full traces."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from test_native_mac_display import RETAINED

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--campaign',type=Path,nargs='+',required=True)
    p.add_argument('--packed',type=Path,required=True)
    p.add_argument('--report',type=Path,help='Keep a separate report when reusing an existing packed build')
    a=p.parse_args()
    cases=[];updates=0
    for folder in a.campaign:
        manifest=json.loads((folder/'validation.json').read_text());assert manifest['passed']
        for case in manifest['cases']:
            path=folder/case['entry_file'];entry=path.read_bytes()
            buttons=(folder/case['input_file']).read_bytes()
            assert hashlib.sha256(entry).hexdigest()==case['entry_sha256']
            assert hashlib.sha256(buttons).hexdigest()==case['input_sha256']
            buttons=buttons[:case['compared_updates']];exe='invincible.exe' if case['invincible'] else 'mortal.exe'
            old=subprocess.check_output([str((folder/exe).resolve()),str(case['match']),str(path.resolve())],input=buttons)
            new=subprocess.check_output([str((a.packed/exe).resolve()),str(case['match']),str(path.resolve()),'context'],input=buttons)
            assert len(old)==len(buttons)*2048 and len(new)==len(buttons)*2055
            prior=entry;pose=entry[0x61];getup=entry[0x70];referee=entry[0x71];diff=None
            for i in range(len(buttons)):
                expected=old[i*2048:(i+1)*2048];actual=new[i*2055:(i+1)*2055]
                queued=int(bool(prior[0x60]) and not prior[0x60]&128)
                if queued:pose=prior[0x61];getup=prior[0x70];referee=prior[0x71]
                remaining=180-(expected[0x302]*60+expected[0x304]*10+expected[0x305])
                display=bytes((pose,queued,prior[0x15],remaining//60,remaining%60,getup,referee))
                bad=[x for x in RETAINED if expected[x]!=actual[x]]
                if bad or display!=actual[2048:]:
                    diff=dict(update=i+1,ram={f'{x:03x}':dict(expected=expected[x],actual=actual[x]) for x in bad},
                        display=dict(expected=list(display),actual=list(actual[2048:])))
                    break
                updates+=1;prior=expected
            item=dict(case=case['case'],updates=len(buttons),first_difference=diff);cases.append(item)
            print(case['case'],diff,flush=True)
    report=dict(passed=all(c['first_difference'] is None for c in cases),component_only=True,avr_verified=False,
        matching_updates=updates,cases=cases,build=json.loads((a.packed/'build.json').read_text()))
    (a.report or a.packed/'context-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS' if report['passed'] else 'FAIL',len(cases),'cases;',updates,'RAM/committed-context/UI updates')
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
