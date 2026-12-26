"""Capture physical defensive inputs against the untouched shipping build."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from contextlib import contextmanager

CASES={'left':[(20,64),(28,0)],'right':[(20,128),(28,0)],
       'guard':[(20,32),(28,0)],'duck':[(20,32),(24,0),(26,32),(34,0)]}
SCRIPTS={**CASES,'body':[(20,1),(28,0)],
 'right-body':[(20,2),(28,0)],'left-head':[(20,17),(28,0)],
 'right-head':[(20,18),(28,0)],'star':[(20,8),(28,0)]}


@contextmanager
def running_emulator(command,**options):
    process=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**options)
    try:yield process
    finally:
        process.terminate()
        try:process.wait(timeout=10)
        except subprocess.TimeoutExpired:process.kill();process.wait()


def main():
    root=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',nargs='+',choices=SCRIPTS,default=list(CASES))
    p.add_argument('--port',type=int,default=19223)
    p.add_argument('--out',type=Path,default=root/'build/128k-current/defensive-references')
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,PUNCHOUT_PROBE_DIR=str(root/'default/crowd-playable'),PUNCHOUT_API_PORT=str(args.port))
    command=[str(root.parents[1]/'tools/CUzeboxEX/cuzebox'),'--headless','--paused','--unthrottled',
             '--api-port',str(args.port),'--config',str(root/'build/128k-current/neutral-bout/cuzebox.cfg'),
             str(root/'default/crowd-playable/PUNCHOUT.UZE')]
    with socket.socket() as reservation:reservation.bind(('127.0.0.1',args.port))
    with running_emulator(command) as emulator:
        for _ in range(100):
            try:
                with socket.create_connection(('127.0.0.1',args.port),timeout=.2):break
            except OSError:
                assert emulator.poll() is None;time.sleep(.1)
        else:raise TimeoutError('Reference CUEX')
        for name in args.cases:
            out=args.out/name;out.mkdir(exist_ok=True)
            script=out/'input-script.json'
            script.write_text(json.dumps([dict(tick=t,mask=m) for t,m in SCRIPTS[name]],indent=2)+'\n')
            with (out/'capture.log').open('w') as log:
                subprocess.run([sys.executable,'-B',str(root/'tools/capture_sandman_opening_reference.py'),str(out),
                    '--trace-updates','1200','--whole-bout','--trace-core-state','--trace-hud',
                    '--entry-state',str(root/'build/128k-current/sandman-aligned-bout-reference/pre-update.bin'),
                    '--input-script',str(script)]+(['--screenshot-tick','40'] if name not in CASES else []),env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            rows=json.loads((out/'pose-trace.json').read_text())
            assert rows[-1].get('fight_over'),(name,'Incomplete bout')
            print(json.dumps(dict(case=name,updates=len(rows),mac_poses=sorted({r['mac'] for r in rows if r['mac'] is not None}),opponent_poses=sorted({r['pose'] for r in rows if r['pose'] is not None}))),flush=True)


if __name__=='__main__':main()
