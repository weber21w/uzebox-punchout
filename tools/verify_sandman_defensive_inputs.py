"""Verify each captured defensive sequence against one identical 128-KiB UZE."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from capture_sandman_input_cases import CASES,SCRIPTS


def main():
    root=Path(__file__).resolve().parents[1];base=root/'build/128k-current'
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',nargs='+',choices=SCRIPTS)
    p.add_argument('--punching',action='store_true')
    p.add_argument('--port',type=int,default=19243)
    p.add_argument('--out',type=Path,default=base/'defensive-input-a')
    p.add_argument('--sd-preset',choices=('SLOW','NORMAL','FAST'))
    args=p.parse_args()
    if args.cases is None:args.cases=list(SCRIPTS if args.punching else CASES)
    if 'body' in args.cases and not args.punching:p.error('body requires --punching')
    prefix='punching-input' if args.punching else 'defensive-input'
    command=[sys.executable,'-B',str(root/'tools/probe_128k_handoff_stream.py'),
        '--assets',str(base/'cropped'),'--match','11','--round','2',
        '--verify-all-frames','--prepare-opening-mac','--common-first','--scan-opening-fight',
        '--check-opening-update','--check-packed-tables','--direct-tables','--prepare-opening-update',
        '--flash-table-directory','--check-scheduled-pose','--reuse-pose-rows','--stream-pose-record',
        '--prefetch-pose-record','--verify-first-pose-request','--verify-second-pose-request',
        '--verify-live-crowd','--verify-gameplay-updates','1200' if args.punching else '979','--cache-crowd','--defensive-mac',
        '--out',str(args.out),'--port',str(args.port)]
    if args.sd_preset:command+=['--sd-preset',args.sd_preset]
    if args.punching:command+=['--punching']
    expected=hashlib.sha256((base/('punching' if args.punching else 'defensive-mac')/'PORASTER.UZE').read_bytes()).hexdigest()
    for name in args.cases:
        suffix='-slow' if args.sd_preset=='SLOW' else ''
        reference=base/'defensive-references'/name
        with (base/f'{prefix}-{name}{suffix}.log').open('w') as log:
            subprocess.run(command+['--opening-reference',str(reference),'--input-script',str(reference/'input-script.json')],
                           stdout=log,stderr=subprocess.STDOUT,check=True)
        report=json.loads((args.out/'stream-timing.json').read_text())
        assert report['diagnostic_sha256']==expected,'Input test used a different cartridge'
        updates=json.loads((reference/'bout-pacing.json').read_text())['updates']
        assert report['neutral_bout_complete'] and report['last_verified_update']==updates
        if args.punching:
            from punching_assets import annotate_lifetimes
            annotate_lifetimes(report,json.loads((reference/'pose-trace.json').read_text()))
        (base/f'{prefix}-{name}{suffix}.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(dict(case=name,cartridge_sha256=expected,updates=updates,stack_guard=report['untouched_stack_guard_bytes'])),flush=True)


if __name__=='__main__':main()
