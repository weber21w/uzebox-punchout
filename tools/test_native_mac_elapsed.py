#!/usr/bin/env python3
"""Prove native elapsed-clock storage against all v20 ROM-validated traces.

Only the clock's three representation bytes are converted in the oracle.
Every other retained byte, committed PPU pose/scroll and UI countdown must
match the preserved executables. No reference reset occurs inside a replay.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
from test_native_mac_display import RETAINED

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--campaign',type=Path,nargs='+',required=True)
    p.add_argument('--packed',type=Path,required=True);a=p.parse_args()
    reports=[];updates=0
    for folder in a.campaign:
        manifest=json.loads((folder/'validation.json').read_text());assert manifest['passed']
        for case in manifest['cases']:
            path=folder/case['entry_file'];entry=path.read_bytes()
            buttons=(folder/case['input_file']).read_bytes()
            assert hashlib.sha256(entry).hexdigest()==case['entry_sha256']
            assert hashlib.sha256(buttons).hexdigest()==case['input_sha256']
            buttons=buttons[:case['compared_updates']]
            exe='invincible.exe' if case['invincible'] else 'mortal.exe'
            golden=subprocess.check_output([str((folder/exe).resolve()),str(case['match']),str(path.resolve())],input=buttons)
            actual=subprocess.check_output([str((a.packed/exe).resolve()),str(case['match']),str(path.resolve()),'elapsed'],input=buttons)
            assert len(golden)==len(buttons)*2048 and len(actual)==len(buttons)*2053
            previous=entry;pose=84;diff=None
            for tick in range(len(buttons)):
                old=bytearray(golden[tick*2048:(tick+1)*2048]);new=actual[tick*2053:(tick+1)*2053]
                ui=bytes((old[0x302],old[0x304]*10+old[0x305]))
                elapsed=180-(ui[0]*60+ui[1])
                old[0x302]=elapsed//60;old[0x304]=elapsed%60//10;old[0x305]=elapsed%10
                queued=int(bool(previous[0x60]) and not previous[0x60]&128)
                if queued:pose=previous[0x61]
                display=bytes((pose,queued,previous[0x15]))+ui
                bad=[x for x in RETAINED if new[x]!=old[x]]
                if bad or new[2048:]!=display:
                    diff=dict(update=tick+1,ram={f'{x:03x}':dict(expected=old[x],actual=new[x]) for x in bad},
                        display=dict(expected=list(display),actual=list(new[2048:])))
                    break
                updates+=1;previous=old
            item=dict(case=case['case'],updates=len(buttons),first_difference=diff);reports.append(item)
            print(case['case'],diff,flush=True)
    report=dict(passed=all(v['first_difference'] is None for v in reports),component_only=True,
        avr_verified=False,matching_updates=updates,cases=reports,
        clock_representation_bytes=[0x302,0x304,0x305],ui_countdown_matches=True,
        build=json.loads((a.packed/'build.json').read_text()))
    (a.packed/'elapsed-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS' if report['passed'] else 'FAIL',len(reports),'cases;',updates,'logical RAM/display/UI updates')
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
