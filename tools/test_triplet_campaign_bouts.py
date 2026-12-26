"""Audit controller-only complete bouts across the 128K roster.

The emulator observes every publication without stopping the CPU. No core,
clock, SPI RAM or outcome fixtures are injected. Don Flamenco receives real
body-punch inputs to start his challenge; other opponents receive neutral pads.
"""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign-lifetimes')
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--slow',action='store_true')
    p.add_argument('--collect-failures',action='store_true')
    args=p.parse_args();base=args.base.resolve();out=base/('bouts-slow' if args.slow else 'bouts-normal');out.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    cartridge_sha=hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest();_,symbols=load(base/'Playable.elf')
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    port=20029 if args.slow else 20028;cases=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name,check=True):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc']&32767==address,(name,c.cmd('READ_REGS'));return
                    if check:assert not get('po_error'),(name,get('po_error'),get('po_scene'))
                    time.sleep(.01)
                raise TimeoutError((name,get('po_error'),get('po_scene')))
            def press(mask):c.cmd(f'SET_INPUT 0 {mask} 8');c.run(8);c.cmd('CLEAR_INPUT 0');c.run(4)
            until('po_ui_started',False);assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            until('po_ui_scene_loaded');c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');c.cmd('CLEAR_INPUT 0');c.run(4)
            assert get('po_scene')==14
            for match in args.matches:
                assert get('po_scene')==14
                for _ in range((match-get('po_opponent'))%14):press(128)
                assert get('po_opponent')==match
                c.cmd('SET_INPUT 0 4 8');until('po_ui_fight_loaded');c.cmd('CLEAR_INPUT 0')
                assert not get('po_scene') and get('po_opponent')==match
                marker=symbols['po_crowd_frame_done']//2
                c.cmd('LOGICAL CLEAR');c.cmd(f'LOGICAL CONFIG {marker} {marker} 1 20000000 0')
                fields=(('po_ticks',2),('po_epoch',1),('po_pose',1),('po_mac',1),('po_phase',1),('po_health',1),('po_opp_health',1))
                for name,n in fields:c.cmd(f'LOGICAL RANGE SRAM {symbols[name]&4095} {n}')
                if match==3:
                    c.cmd('LOGICAL INPUT 0 16')
                    for _ in range(20):c.cmd('LOGICAL INPUT 1 8');c.cmd('LOGICAL INPUT 0 40')
                c.cmd('LOGICAL INPUT 0 6000');c.cmd('LOGICAL START 0');c.cmd('RESUME')
                deadline=time.monotonic()+240
                while time.monotonic()<deadline:
                    assert not get('po_error'),(match,get('po_error'))
                    if get('po_scene') in (15,16,17,18) and get('po_enabled'):
                        c.cmd('PAUSE');break
                    state=c.cmd('GET_STATE')
                    if state['paused']:
                        status=c.cmd('LOGICAL STATUS')
                        if status['status']=='timeout' and get('po_phase')==4:
                            # No more fight publications occur during the
                            # terminal fade and SD result load. Retain the
                            # finished trace while allowing that UI work.
                            c.cmd('LOGICAL STOP');c.cmd('RESUME');continue
                        raise AssertionError(('Logical run stopped before result',match,status,get('po_ticks',2),get('po_scene'),
                            get('po_phase'),get('po_loading'),get('po_pause'),c.cmd('READ_REGS')))
                    time.sleep(.02)
                else:raise TimeoutError(('Complete bout',match,get('po_ticks',2),get('po_scene')))
                c.cmd('LOGICAL STOP');path=out/f'm{match:02}.jsonl';path.unlink(missing_ok=True);c.cmd(f'LOGICAL EXPORT {path}')
                records=[json.loads(line) for line in path.read_text().splitlines()];header=records.pop(0)
                assert header['records']==len(records) and records
                rows=[]
                for record in records:
                    b=bytes.fromhex(record['hex']);assert len(b)==8
                    rows.append(dict(tick=int.from_bytes(b[:2],'little'),epoch=b[2],pose=b[3],mac=b[4],phase=b[5],health=b[6],opponent_health=b[7]))
                gaps=[dict(tick=b['tick'],tick_delta=b['tick']-a['tick'],raster_delta=(b['epoch']-a['epoch'])&255)
                    for a,b in zip(rows,rows[1:]) if b['tick']!=a['tick']+1 or (b['epoch']-a['epoch'])&255!=1]
                case=dict(match=match,updates=get('po_ticks',2),publications=len(rows),result_scene=get('po_scene'),
                    gaps=gaps,trace_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),physical_body_inputs=match==3)
                cases.append(case);(out/'progress.json').write_text(json.dumps(cases,indent=2)+'\n');print(case,flush=True)
                if not args.collect_failures:assert not gaps,('Bout pacing',case)
                assert rows[0]['tick']==1 and rows[-1]['tick']+1==case['updates'],('Incomplete publication trace',case,rows[:1],rows[-1:])
                if match!=args.matches[-1]:
                    c.cmd('CLEAR_INPUT 0');c.run(4);c.cmd('SET_INPUT 0 4 8');until('po_ui_scene_loaded')
                    c.cmd('CLEAR_INPUT 0');c.run(4);assert get('po_scene')==14
            at=symbols['__heap_start']&65535;guard=bytearray()
            while at<4352:
                n=min(128,4352-at,4096-(at&4095));part=c.read(at,n);assert len(part)==n;guard+=part;at+=n
            untouched=next((i for i,v in enumerate(guard) if v!=165),len(guard));assert untouched>=32,untouched
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()==cartridge_sha
    report=dict(passed=not any(r['gaps'] for r in cases),capacity=131072,slow=args.slow,ram_injection=False,compiled_entry_fixture=False,
        complete_game=False,all_opponents=set(args.matches)==set(range(14)),cases=cases,updates=sum(r['updates'] for r in cases),
        every_publication_observed=True,stack_guard_at_least=untouched,cartridge_sha256=cartridge_sha,
        elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Observed',len(cases),'complete controller bouts; pacing passed:',report['passed'],flush=True)
    assert report['passed'],'See complete bout pacing report'


if __name__=='__main__':main()
