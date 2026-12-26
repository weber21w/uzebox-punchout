"""Compare every opening fight frame with the shipping native campaign."""
import argparse,hashlib,json,subprocess,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--wait-for-roster',action='store_true')
    args=p.parse_args();base=args.base.resolve();out=base/'native-campaign';out.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True);cart=hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest();cases=[]
    for match in args.matches:
        opening=base/'campaign-normal'/f'm{match:02}'/'validation.json';deadline=time.monotonic()+600
        while args.wait_for_roster and not opening.exists():
            assert time.monotonic()<deadline,('Waiting for opening',match);time.sleep(1)
        prior=json.loads(opening.read_text());assert prior['passed'] and prior['cartridge_sha256']==cart
        with (out/f'm{match:02}.log').open('w') as log:
            subprocess.run([sys.executable,'-B',str(ROOT/'tools/capture_native_campaign_opening.py'),'--base',str(base),'--match',str(match)],
                cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
        report=out/f'm{match:02}'/'validation.json';r=json.loads(report.read_text())
        assert r['passed'] and r['cartridge_sha256']==cart and not r['ram_injection']
        cases.append(dict(match=match,native_pixels_exact=True,report=str(report.relative_to(ROOT)),sha256=hashlib.sha256(report.read_bytes()).hexdigest()))
        print(cases[-1],flush=True)
    assert hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()==cart
    report=dict(passed=True,all_opponents=set(args.matches)==set(range(14)),cases=cases,ram_injection=False,
        cartridge_sha256=cart,source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/capture_native_campaign_opening.py')})
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Passed',len(cases),'native campaign graphics',flush=True)

if __name__=='__main__':main()
