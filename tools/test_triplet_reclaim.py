"""Watch proposed dead SPI ranges through all controller-driven fight bouts.

This supplements source/format bounds for every Mac descriptor, SFX stream
and PCM sample. It does not prove unused ranges in unrelated scene formats.
"""
import hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient
from triplet_reclaim import dead_ranges

ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'build/triplet-loader';OUT=ROOT/'build/triplet-reclaim'


def main():
    OUT.mkdir(exist_ok=True);(OUT/'validation.json').unlink(missing_ok=True)
    sd=OUT/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    shutil.copyfile(BASE/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
    cartridge_sha=hashlib.sha256((sd/'PUNCHOUT.UZE').read_bytes()).hexdigest()
    elf_sha=hashlib.sha256((BASE/'Playable.elf').read_bytes()).hexdigest()
    cfg=OUT/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(BASE/'Playable.elf');cases=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port','19901','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=OUT,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(19901,process)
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
            until('po_loader_loaded');assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            for match in (11,12,13,*range(11)):
                assert get('po_opponent')==match and not get('po_error')
                image=(BASE/f'images/fight-{match:02}.bin').read_bytes();ranges=dead_ranges(image)
                for slot,region in enumerate(ranges):
                    at,n=region['address'],region['bytes'];c.cmd(f'WATCH SET {slot} SPIRAM RW {at} {at+n-1}')
                c.cmd('WATCH HIT CLEAR');c.cmd('CLEAR_INPUT 0');c.cmd('RESUME');deadline=time.monotonic()+240;don_at=-10000
                while time.monotonic()<deadline:
                    state=c.cmd('GET_STATE')
                    assert not state['paused'],('reclaimed range accessed',match,c.cmd('WATCH HIT'),c.cmd('READ_REGS'))
                    assert not get('po_error'),(match,get('po_error'))
                    tick,phase=get('po_ticks',2),get('po_phase')
                    if match==3 and tick-don_at>1100 and phase==0:
                        c.cmd('QUEUE_INPUT 0 0 16 '+' '.join('1 8 0 40' for _ in range(20)));don_at=tick
                    if phase==4:break
                    time.sleep(.01)
                else:raise TimeoutError(('bout',match,get('po_ticks',2)))
                c.cmd('PAUSE');c.cmd('WATCH CLEAR ALL')
                case=dict(match=match,updates=get('po_ticks',2),missed=get('po_missed',2),
                    ranges=ranges,reclaimed_bytes=sum(v['bytes'] for v in ranges),
                    image_sha256=hashlib.sha256(image).hexdigest())
                cases.append(case);print(case,flush=True)
                (OUT/'progress.json').write_text(json.dumps(cases,indent=2)+'\n')
                if match!=10:c.cmd('SET_INPUT 0 4 8');until('po_loader_loaded')
        finally:c.close();process.terminate()
    assert cartridge_sha==hashlib.sha256((BASE/'PUNCHOUT.UZE').read_bytes()).hexdigest()
    assert elf_sha==hashlib.sha256((BASE/'Playable.elf').read_bytes()).hexdigest()
    report=dict(passed=True,capacity=131072,ram_injection=False,read_and_write_watchpoints=True,
        cases=cases,matches=len(cases),updates=sum(v['updates'] for v in cases),
        reclaimed_bytes_per_match=cases[0]['reclaimed_bytes'],source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/triplet_reclaim.py',ROOT/'src/TripletPrepare.inc',ROOT/'src/TripletCrowd.inc',
             ROOT/'default/training-runtime/PlayableAudio.c')},
        cartridge_sha256=cartridge_sha,elf_sha256=elf_sha)
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
