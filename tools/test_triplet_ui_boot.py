"""Cold boot the original UI, then enter a fight through its title shortcut."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from PIL import Image
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'build/triplet-ui-budget'


def main():
    global BASE
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--slow',action='store_true')
    parser.add_argument('--base',type=Path,default=BASE)
    parser.add_argument('--intro',action='store_true');parser.add_argument('--bout',action='store_true');args=parser.parse_args()
    BASE=args.base.resolve()
    out=BASE/('bout' if args.bout else 'intro' if args.intro else 'slow' if args.slow else 'normal');out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(BASE/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(p.name for p in sd.iterdir())==['PUNCHOUT.UZE']
    cartridge_sha=hashlib.sha256((sd/'PUNCHOUT.UZE').read_bytes()).hexdigest()
    elf_sha=hashlib.sha256((BASE/'Playable.elf').read_bytes()).hexdigest()
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    _,symbols=load(BASE/'Playable.elf');samples=[];port=19898 if args.bout else 19897 if args.intro else 19896 if args.slow else 19895
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name,errors=True):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        pc=c.cmd('READ_REGS')['pc'];assert pc&32767==address,(name,pc,get('po_error'));return
                    if errors:assert not get('po_error'),(name,get('po_error'),get('po_sd_reads',2))
                    time.sleep(.01)
                raise TimeoutError((name,get('po_error'),get('po_page'),get('po_scene')))
            until('po_ui_started',False);assert not get('po_error')
            assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            until('po_ui_scene_loaded');assert get('po_scene')==81
            samples.append(dict(scene=81,field=c.cmd('GET_STATE')['frame']))
            c.run(2);c.cmd(f'SCREENSHOT {out/"copyright.png"}')
            c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');assert get('po_scene')==14
            c.cmd('CLEAR_INPUT 0');c.run(4);c.cmd(f'SCREENSHOT {out/"title.png"}')
            samples.append(dict(scene=14,field=c.cmd('GET_STATE')['frame']))
            assert get('po_opponent')==0
            for _ in range(3):
                c.cmd('SET_INPUT 0 64 8');c.run(8);c.cmd('CLEAR_INPUT 0');c.run(4)
            assert get('po_opponent')==11,('title controls',get('po_opponent'))
            if args.intro:
                for _ in range(4):
                    c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded')
                    scene=get('po_scene');sample=dict(scene=scene,field=c.cmd('GET_STATE')['frame']);samples.append(sample);print(sample,flush=True)
                    c.cmd('CLEAR_INPUT 0');c.run(4)
                    if scene==93:break
                assert scene==93,samples
                until('po_ui_fight_loaded')
            else:c.cmd('SET_INPUT 0 4 8');until('po_ui_fight_loaded')
            assert get('po_page')==1 and not get('po_scene')
            c.cmd('CLEAR_INPUT 0');c.run(5)
            assert get('po_ticks',2)>0 and not get('po_error')
            c.cmd('SET_INPUT 0 1 8');c.run(5);assert get('po_action') in (5,6)
            c.cmd('CLEAR_INPUT 0');c.run(2);c.cmd(f'SCREENSHOT {out/"fight.png"}')
            samples.append(dict(match=get('po_opponent'),ticks=get('po_ticks',2),missed=get('po_missed',2)))
            if args.bout:
                until('po_ui_scene_loaded');assert get('po_scene')==18,('result scene',get('po_scene'),get('po_error'))
                samples.append(dict(scene=18,ticks=get('po_ticks',2),field=c.cmd('GET_STATE')['frame']))
                c.run(2);c.cmd(f'SCREENSHOT {out/"result.png"}')
            for picture in ('copyright.png','title.png','fight.png'):
                assert Image.open(out/picture).convert('RGB').getbbox() is not None
            start=symbols['__heap_start']&65535;guard=bytearray()
            while start<4352:
                n=min(128,4352-start,4096-(start&4095));part=c.read(start,n)
                assert len(part)==n;guard+=part;start+=n
            untouched=next((i for i,v in enumerate(guard) if v!=165),len(guard));assert untouched>=16,untouched
            status=c.cmd('SD_STATUS');assert status['model']['preset']==(1 if args.slow else 2)
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert cartridge_sha==hashlib.sha256((BASE/'PUNCHOUT.UZE').read_bytes()).hexdigest(),'cartridge changed during test'
    assert elf_sha==hashlib.sha256((BASE/'Playable.elf').read_bytes()).hexdigest(),'ELF changed during test'
    report=dict(passed=True,capacity=131072,ram_injection=False,original_title_controls=True,
        title_shortcut_fight=not args.intro,first_round_intro_completed=args.intro,
        fight_to_result_scene_completed=args.bout,original_intro_handoff_verified=False,campaign_verified=False,
        slow=args.slow,samples=samples,stack_guard_at_least=untouched,
        cartridge_sha256=cartridge_sha,elf_sha256=elf_sha,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
