"""Build and boot each entrance from its own single-file 128-KiB cartridge."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dynamic-rows',action='store_true')
    p.add_argument('--slow',action='store_true');p.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    p.add_argument('--resources',type=Path)
    p.add_argument('--out',type=Path);p.add_argument('--port',type=int,default=19909)
    p.add_argument('--rounds',type=int,nargs='+',default=[2,3])
    args=p.parse_args();folder='triplet-movie-roster-dynamic' if args.dynamic_rows else 'triplet-movie-roster-stable'
    if args.resources:folder='triplet-movie-roster-'+args.resources.name.replace('triplet-movies-','')
    out=args.out.resolve() if args.out else ROOT/'build'/folder;out.mkdir(exist_ok=True);name='slow' if args.slow else 'normal'
    report_path=out/(name+'-validation.json');report_path.write_text(json.dumps(dict(passed=False,status='running'))+'\n')
    cases=[]
    for match in args.matches:
        for round_no in args.rounds:
            base=out/f'm{match:02}-r{round_no}';log=out/f'm{match:02}-r{round_no}-{name}.log'
            with log.open('w') as stream:
                command=[sys.executable,'-B','tools/build_triplet_movie_player.py','--match',str(match),'--round',str(round_no),
                    '--dynamic-rows' if args.dynamic_rows else '--stable-colors','--out',str(base)]
                if args.resources:command+=['--resource',str(args.resources/f'm{match:02}-r{round_no}.bin')]
                built=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT).returncode
                tested=None
                if not built:
                    command=[sys.executable,'-B','tools/test_triplet_movie_player.py','--base',str(base),'--port',str(args.port)]
                    if args.slow:command+=['--slow']
                    tested=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT).returncode
            case=dict(match=match,round=round_no,passed=built==0 and tested==0,build_exit=built,test_exit=tested,log=str(log.relative_to(ROOT)))
            if case['passed']:
                path=base/name/'validation.json';case['validation']=str(path.relative_to(ROOT))
                case['validation_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            cases.append(case);print(case,flush=True)
            report_path.write_text(json.dumps(dict(passed=False,status='running',cases=cases),indent=2)+'\n')
    report=dict(passed=all(v['passed'] for v in cases),diagnostic_only=True,gameplay=False,
        capacity=131072,slow=args.slow,cases=cases,complete_game=False,fight_handoff_verified=False,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    report_path.write_text(json.dumps(report,indent=2)+'\n')
    assert report['passed'],[v for v in cases if not v['passed']]


if __name__=='__main__':main()
