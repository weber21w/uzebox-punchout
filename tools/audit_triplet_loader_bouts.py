"""Audit actual one-file neutral play across the roster; report every gap."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-loader'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=19890)
    p.add_argument('--limit',type=int,default=6000);args=p.parse_args()
    out=OUT/'bout-audit';out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(OUT/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(p.name for p in sd.iterdir())==['PUNCHOUT.UZE']
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(OUT/'Playable.elf');cases=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(args.port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(args.port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc']&32767==address;return
                    time.sleep(.02)
                raise TimeoutError(name)
            until('po_loader_loaded');assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            for match in (11,12,13,*range(11)):
                assert get('po_opponent')==match and get('po_ticks',2)==1 and not get('po_error')
                c.cmd('CLEAR_INPUT 0');history=[];last_missed=0;fields=0
                while fields<args.limit and get('po_phase') not in (4,6):
                    c.run(120);fields+=120
                    assert not get('po_error'),(match,get('po_error'),get('po_ticks',2))
                    missed=get('po_missed',2)
                    if missed!=last_missed:
                        history.append(dict(tick=get('po_ticks',2),missed=missed,phase=get('po_phase'),pose=get('po_pose')))
                        last_missed=missed
                case=dict(match=match,updates=get('po_ticks',2),phase=get('po_phase'),round=c.read(symbols['core']+6)[0],
                    complete_bout=get('po_phase')==4,missed_fields=get('po_missed',2),max_gap=get('po_driver_max_gap'),
                    mac_health=get('po_health'),opponent_health=get('po_opp_health'),history=history)
                cases.append(case);(out/'progress.json').write_text(json.dumps(cases,indent=2)+'\n');print('bout',case,flush=True)
                if match!=10:
                    c.cmd('SET_INPUT 0 4 8');until('po_loader_loaded')
            start=symbols['__heap_start']&4095;guard=c.read(start,4096-start)
            untouched=next((i for i,v in enumerate(guard) if v!=165),len(guard));assert untouched>=32,untouched
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    report=dict(audit_complete=True,capacity=131072,ram_injection=False,cases=cases,
        all_bouts_complete=all(r['complete_bout'] for r in cases),all_pacing_pass=all(r['missed_fields']==0 for r in cases),
        entire_game_verified=False,stack_guard_at_least=untouched,
        cartridge_sha256=hashlib.sha256((OUT/'PUNCHOUT.UZE').read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))


if __name__=='__main__':main()
