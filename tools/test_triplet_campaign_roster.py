"""Check every original first entrance and live handoff in the 128K campaign."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign')
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--slow',action='store_true')
    p.add_argument('--collect-failures',action='store_true')
    args=p.parse_args();base=args.base.resolve();kind='slow' if args.slow else 'normal'
    out=base/f'roster-{kind}';out.mkdir(exist_ok=True);(out/'validation.json').unlink(missing_ok=True)
    package=json.loads((base/'package.json').read_text());cases=[]
    for match in args.matches:
        command=[sys.executable,'-B',str(ROOT/'tools/test_triplet_campaign.py'),'--base',str(base),'--match',str(match)]
        if args.slow:command.append('--slow')
        with (out/f'm{match:02}.log').open('w') as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,cwd=ROOT)
        if result.returncode:
            assert args.collect_failures,('Campaign entrance failed',match,str(out/f'm{match:02}.log'))
            cases.append(dict(match=match,passed=False,exit_code=result.returncode,log=str((out/f'm{match:02}.log').relative_to(ROOT))))
            print(cases[-1],flush=True);continue
        path=base/f'campaign-{kind}'/f'm{match:02}'/'validation.json';r=json.loads(path.read_text())
        assert r['passed'] and not r['ram_injection'] and not r['compiled_entry_fixture']
        assert r['cartridge_sha256']==package['cartridge_sha256'] and r['elf_sha256']==package['elf_sha256']
        cases.append(dict(match=match,passed=True,commits=len(r['commits']),handoff=r['expected_handoff'],late=r['late'],ticks=r['ticks'],
            report=str(path.relative_to(ROOT)),report_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        print(cases[-1],flush=True)
    assert hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()==package['cartridge_sha256']
    report=dict(passed=all(r['passed'] for r in cases),capacity=131072,slow=args.slow,ram_injection=False,compiled_entry_fixture=False,
        complete_game=False,all_first_entrances=set(args.matches)==set(range(14)),cases=cases,
        cartridge_sha256=package['cartridge_sha256'],elf_sha256=package['elf_sha256'],
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/test_triplet_campaign.py')})
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Checked',len(cases),kind,'campaign entrances; passed:',report['passed'],flush=True)
    assert report['passed'],'See campaign entrance failure logs'


if __name__=='__main__':main()
