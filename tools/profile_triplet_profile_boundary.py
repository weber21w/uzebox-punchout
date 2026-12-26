"""Observe the last Glass Joe profile-change stall using controller input."""
import hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'build/triplet-loader';OUT=BASE/'profile-boundary'


def main():
    OUT.mkdir(exist_ok=True);sd=OUT/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    shutil.copyfile(BASE/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
    cartridge_sha=hashlib.sha256((sd/'PUNCHOUT.UZE').read_bytes()).hexdigest()
    cfg=OUT/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(BASE/'Playable.elf');samples=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port','19893','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=OUT,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(19893,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc']&32767==address;return
                    time.sleep(.01)
                raise TimeoutError(name)
            until('po_loader_loaded')
            for match in (12,13,0):
                c.cmd('SET_INPUT 0 4 8');until('po_loader_loaded');assert get('po_opponent')==match
                c.cmd('CLEAR_INPUT 0');until('po_loader_frame_done')
            c.run(817)
            while get('po_ticks',2)<824:
                until('po_prepare_mac_done')
                row=dict(tick=get('po_ticks',2),stage='mac_done',cycle=c.cmd('READ_REGS')['cycle'],
                    epoch=get('po_epoch'),sync_pulse=get('sync_pulse'),sync_phase=get('sync_phase'),
                    sync_flags=get('sync_flags'),
                    profile=c.read(symbols['po_crowd_front']+8,1)[0],missed=get('po_missed',2))
                samples.append(row);print(row,flush=True)
                until('po_loader_frame_done')
                row=dict(tick=get('po_ticks',2),stage='published',cycle=c.cmd('READ_REGS')['cycle'],
                    epoch=get('po_epoch'),sync_pulse=get('sync_pulse'),sync_phase=get('sync_phase'),missed=get('po_missed',2))
                samples.append(row);print(row,flush=True)
        finally:c.close();process.terminate()
    assert cartridge_sha==hashlib.sha256((BASE/'PUNCHOUT.UZE').read_bytes()).hexdigest()
    report=dict(samples=samples,ram_injection=False,cartridge_sha256=cartridge_sha)
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
