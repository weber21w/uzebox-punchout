"""Validate every punch type against complete native round-two bout traces."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CASES=('body','right-body','left-head','right-head','star')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign-lifetimes')
    p.add_argument('--cases',nargs='+',choices=CASES,default=list(CASES));p.add_argument('--slow',action='store_true')
    args=p.parse_args();base=args.base.resolve();kind='slow' if args.slow else 'normal'
    out=base/f'inputs-{kind}';out.mkdir(exist_ok=True);(out/'validation.json').unlink(missing_ok=True)
    package=json.loads((base/'package.json').read_text());cases=[]
    for name in args.cases:
        command=[sys.executable,'-B',str(ROOT/'tools/test_triplet_campaign_round.py'),'--base',str(base),'--bout',
            '--reference',str(ROOT/'build/128k-current/defensive-references'/name)]
        if args.slow:command.append('--slow')
        with (out/f'{name}.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,cwd=ROOT)
        path=base/f'round-{kind}-{name}'/'validation.json';r=json.loads(path.read_text());bout=r['whole_bout']
        assert r['passed'] and r['first_fight_raster_exact'] and r['handoff']==469 and bout['native_pose_trace_exact']
        assert not r['spi_ram_injection'] and r['cartridge_sha256']==package['cartridge_sha256'] and r['elf_sha256']==package['elf_sha256']
        cases.append(dict(case=name,updates=bout['updates'],result_scene=bout['result_scene'],
            report=str(path.relative_to(ROOT)),report_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        print(cases[-1],flush=True)
    assert hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()==package['cartridge_sha256']
    report=dict(passed=True,capacity=131072,slow=args.slow,core_checkpoint_injected=True,spi_ram_injection=False,
        complete_game=False,all_punch_types=set(args.cases)==set(CASES),cases=cases,
        cartridge_sha256=package['cartridge_sha256'],elf_sha256=package['elf_sha256'],
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/test_triplet_campaign_round.py',ROOT/'tools/fight_input_script.py')})
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Passed',len(cases),kind,'native punch bouts',flush=True)


if __name__=='__main__':main()
