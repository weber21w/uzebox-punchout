"""Observe missed-field writes and record native cache keys, without injection."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-loader'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=19891)
    p.add_argument('--limit',type=int,default=6500);args=p.parse_args()
    out=OUT/'stall-capture';out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(OUT/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
    cartridge_sha=hashlib.sha256((sd/'PUNCHOUT.UZE').read_bytes()).hexdigest()
    elf_sha=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest()
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(OUT/'Playable.elf');cases=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(args.port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(args.port,process)
        try:
            def get(name,n=1,signed=False):return int.from_bytes(c.read(symbols[name],n),'little',signed=signed)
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
                c.cmd('CLEAR_INPUT 0');events=[];don_queue_at=-10000
                c.cmd(f"WATCH SET 0 SRAM W {symbols['po_missed']&4095}");c.cmd('WATCH HIT CLEAR');c.cmd('RESUME')
                deadline=time.monotonic()+240
                while time.monotonic()<deadline:
                    state=c.cmd('GET_STATE')
                    if state['paused']:
                        raw=c.read(symbols['po_crowd_front'],16)
                        event=dict(tick=get('po_ticks',2),missed=get('po_missed',2),pose=get('po_pose'),mac=get('po_mac'),
                            x=get('po_x',signed=True),top=int.from_bytes(raw[11:13],'little',signed=True),
                            phase=get('po_phase'),profile=raw[8])
                        events.append(event);print('stall',match,event,flush=True)
                        c.cmd('WATCH HIT CLEAR');c.cmd('RESUME')
                    assert not get('po_error'),(match,get('po_error'))
                    tick=get('po_ticks',2);phase=get('po_phase')
                    if match==3 and tick-don_queue_at>1100 and phase==0:
                        # Native Don Flamenco needs attacks to provoke him.
                        c.cmd('QUEUE_INPUT 0 0 16 '+' '.join('1 8 0 40' for _ in range(20)))
                        don_queue_at=tick
                    if phase in (4,6) or tick>=args.limit:break
                    time.sleep(.01)
                else:raise TimeoutError(('bout',match,get('po_ticks',2),get('po_phase')))
                c.cmd('PAUSE');c.cmd('WATCH CLEAR 0');c.run(1)
                case=dict(match=match,updates=get('po_ticks',2),phase=get('po_phase'),missed_fields=get('po_missed',2),events=events,
                    physical_counterpunch_inputs=match==3)
                cases.append(case);(out/'progress.json').write_text(json.dumps(cases,indent=2)+'\n');print('bout',case,flush=True)
                if match!=10:c.cmd('SET_INPUT 0 4 8');until('po_loader_loaded')
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert cartridge_sha==hashlib.sha256((OUT/'PUNCHOUT.UZE').read_bytes()).hexdigest(),'cartridge changed during capture'
    assert elf_sha==hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),'ELF changed during capture'
    report=dict(capture_complete=True,capacity=131072,ram_injection=False,cases=cases,
        cartridge_sha256=cartridge_sha,elf_sha256=elf_sha,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
