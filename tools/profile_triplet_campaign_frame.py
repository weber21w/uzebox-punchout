"""Observe complete foreground preparation around a controller-only bout field."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True)
    p.add_argument('--match',type=int,required=True);p.add_argument('--tick',type=int,required=True)
    args=p.parse_args();base=args.base.resolve();out=base/f'profile-m{args.match:02}-{args.tick}'
    out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');_,s=load(base/'Playable.elf')
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    samples=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port','20030','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(20030,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(s[name],n),'little')
            def until(name):
                at=s[name]//2
                if c.cmd('READ_REGS')['pc']&32767==at:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {at}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc']&32767==at;return
                    time.sleep(.01)
                raise TimeoutError(name)
            until('po_ui_started');until('po_ui_scene_loaded');c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded')
            c.cmd('CLEAR_INPUT 0');c.run(4)
            for _ in range(args.match):
                c.cmd('SET_INPUT 0 128 8');c.run(8);c.cmd('CLEAR_INPUT 0');c.run(4)
            assert get('po_opponent')==args.match;c.cmd('SET_INPUT 0 4 8');until('po_ui_fight_loaded');c.cmd('CLEAR_INPUT 0')
            c.run(max(0,args.tick-12))
            while get('po_ticks',2)<args.tick-3:until('po_crowd_frame_done')
            while get('po_ticks',2)<args.tick+6:
                for marker in ('po_round_update_complete','po_prepare_pose_ready','po_prepare_opponent_done',
                    'po_prepare_crowd_done','po_prepare_mac_done','po_prepare_profile_begin','po_prepare_profile_done','po_crowd_frame_done'):
                    until(marker);cw=c.read(s['po_storage']+536,16)
                    row=dict(tick=get('po_ticks',2),stage=marker,cycle=c.cmd('READ_REGS')['cycle'],
                        epoch=get('po_epoch'),pulse=get('sync_pulse'),phase=get('sync_phase'),flags=get('sync_flags'),
                        pose=get('po_pose'),mac=get('po_mac'),profile=cw[8],hits=int.from_bytes(cw[4:6],'little'),misses=int.from_bytes(cw[6:8],'little'))
                    samples.append(row);print(row,flush=True)
        finally:c.close();process.terminate()
    (out/'validation.json').write_text(json.dumps(dict(samples=samples,ram_injection=False,
        cartridge_sha256=hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()),indent=2)+'\n')

if __name__=='__main__':main()
