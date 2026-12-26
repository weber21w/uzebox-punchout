"""Capture the shipping campaign's first fight through controller input only."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--match',type=int,default=11)
    p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign');args=p.parse_args()
    base=args.base.resolve();out=base/'native-campaign'/f'm{args.match:02}';out.mkdir(parents=True,exist_ok=True)
    source=ROOT/'default/training-runtime';_,symbols=load(source/'Playable.elf')
    sd=out/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(source/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=4\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port','20022','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(20022,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def scene(expected):
                for _ in range(100):
                    if get('po_scene')==expected and get('po_enabled'):return
                    assert not get('po_error'),get('po_error');c.run(10)
                raise AssertionError(('Scene not reached',expected,get('po_scene')))
            def press(mask,fields=8):
                c.cmd(f'SET_INPUT 0 {mask} {fields}');c.run(fields);c.cmd('CLEAR_INPUT 0');c.run(4)
            c.run(300)
            if get('po_scene')!=14:press(8);scene(14)
            steps=args.match if args.match<=7 else 14-args.match;direction=128 if args.match<=7 else 64
            for _ in range(steps):press(direction)
            assert get('po_opponent')==args.match
            route=[113]
            if args.match in (2,6,12):route.append(110+(0 if args.match==2 else 1 if args.match==6 else 2))
            route.append(39+args.match)
            for expected in route:press(8);scene(expected)
            c.cmd('SET_INPUT 0 8 8');address=symbols['po_crowd_frame_done']//2
            samples=[]
            for tick in range(1,4):
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while not c.cmd('GET_STATE')['paused']:
                    assert not get('po_error'),get('po_error');assert time.monotonic()<deadline;time.sleep(.01)
                assert c.cmd('READ_REGS')['pc']&32767==address
                samples.append(dict(tick=get('po_ticks',2),pose=get('po_pose'),mac=get('po_mac'),epoch=get('po_epoch')))
                core=b''.join(c.read(symbols['core']+at,min(128,1172-at)) for at in range(0,1172,128))
                (out/f'core-{tick}.bin').write_bytes(core)
            c.cmd('SCREENSHOT_SETTINGS PRESET RAW');c.cmd(f'SCREENSHOT {out/"opening-fight.png"}')
        finally:c.close();process.terminate()
    new=base/'campaign-normal'/f'm{args.match:02}'/'opening-fight.png'
    actual=Image.open(new).convert('RGB');native=Image.open(out/'opening-fight.png').convert('RGB')
    assert actual.size==native.size
    delta=ImageChops.difference(actual,native);box=delta.getbbox()
    if box:delta.save(out/'difference.png')
    report=dict(passed=not box,match=args.match,ram_injection=False,shipping_campaign_reference=True,samples=samples,
        screenshot_difference=box,native_cartridge_sha256=hashlib.sha256((source/'PUNCHOUT.UZE').read_bytes()).hexdigest(),
        cartridge_sha256=hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));assert not box,box


if __name__=='__main__':main()
