"""Exercise the packaged UI's real round-return loader from a core checkpoint.

Only paused campaign core/selection state is injected. SPI RAM is loaded by
the unchanged cartridge. This is a round-transition component test, not a
claim that a controller-only campaign reached this checkpoint.
"""
import argparse,hashlib,json,shutil,struct,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource,original_frames
from test_triplet_hardware import Client
from test_triplet_movie_fight import native_reference
from fight_input_script import read_script,apply_event

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign')
    p.add_argument('--reference',type=Path,default=ROOT/'build/128k-current/sandman-bout-reference')
    p.add_argument('--slow',action='store_true');p.add_argument('--bout',action='store_true');args=p.parse_args();base=args.base.resolve()
    ref=args.reference.resolve();events=read_script(ref/'input-script.json') if (ref/'input-script.json').exists() else []
    suffix='-'+ref.name if events else ''
    out=base/(('round-slow' if args.slow else 'round-normal')+suffix);out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    package=json.loads((base/'package.json').read_text());_,symbols=load(base/'Playable.elf')
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    reference_out=out/('slow' if args.slow else 'normal');reference_out.mkdir(exist_ok=True)
    reference=native_reference(reference_out)
    original=resource((ROOT/'default/PUNCHOUT.UZE').read_bytes(),64)
    frames,handoff=original_frames(original[struct.unpack_from('<H',original,288)[0]*512:])
    entry=ref/'pre-update.bin';expected=(ref/'post-update.bin').read_bytes()
    port=20025 if args.slow else 20024;stages=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def core():return b''.join(c.read(symbols['core']+at,min(128,1172-at)) for at in range(0,1172,128))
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
            def stage(name):
                row=dict(name=name,scene=get('po_scene'),counter=get('vsync_counter',2),epoch=get('po_epoch'),ticks=get('po_ticks',2))
                stages.append(row);print(row,flush=True)
            until('po_ui_started',False);until('po_ui_scene_loaded');assert get('po_scene')==81
            c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');assert get('po_scene')==14
            c.cmd('CLEAR_INPUT 0');c.run(4)
            c.write('SRAM',symbols['core']&4095,entry.read_bytes())
            c.write('SRAM',symbols['po_opponent']&4095,b'\x0b');c.write('SRAM',symbols['po_next']&4095,b'\x40')
            c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');assert get('po_scene')==64;stage('first_stage')
            c.cmd('CLEAR_INPUT 0');c.run(4);c.cmd('SET_INPUT 0 8 8')
            until('po_movie_started');c.cmd('CLEAR_INPUT 0');stage('movie');start=get('tm_start',2)
            commits=[]
            for due,_,_ in frames[1:]:
                until('po_movie_commit');age=(get('vsync_counter',2)-start)&65535
                commits.append(age);assert age==due,(due,age,get('po_movie_late'))
            until('po_movie_fight_ready');stage('ready');ready=core()
            assert ready==expected,('Prepared core differs',[(i,a,b) for i,(a,b) in enumerate(zip(ready,expected)) if a!=b][:30])
            until('sub_video_realtime');stage('raster');at_raster=core()
            differences=[(i,a,b) for i,(a,b) in enumerate(zip(at_raster,expected)) if a!=b]
            observation=dict(capacity=c.cmd('MEM_SIZE SPIRAM')['size'],commits=commits,handoff=handoff,stages=stages,
                raster_core_differences=differences,cartridge_sha256=package['cartridge_sha256'],elf_sha256=package['elf_sha256'])
            (out/'observation.json').write_text(json.dumps(observation,indent=2)+'\n')
            assert (get('vsync_counter',2)-start)&65535==handoff
            # Core computation may run ahead of the display. The prepared
            # frame, its HUD and each publication's raster delta are the
            # presentation contract; a partially computed next core is not.
            previous=get('po_epoch');early=[]
            until('po_crowd_frame_done');epoch=get('po_epoch')
            early.append(dict(tick=get('po_ticks',2),epoch=epoch,raster_delta=(epoch-previous)&255));previous=epoch
            observation['early_updates']=early
            (out/'observation.json').write_text(json.dumps(observation,indent=2)+'\n')
            assert early[0]['raster_delta']==1,('First update repeats or skips a presentation',early)
            until('sub_video_realtime');stage('next_raster')
            c.cmd('SCREENSHOT_SETTINGS PRESET RAW');c.cmd(f'SCREENSHOT {out/"first-fight.png"}')
            actual=Image.open(out/'first-fight.png').convert('RGB');native=Image.open(reference).convert('RGB')
            assert actual.size==native.size;delta=ImageChops.difference(actual,native);box=delta.getbbox()
            if box:delta.save(out/'difference.png')
            assert not box,('First fight raster differs',box)
            for _ in range(1):
                until('po_crowd_frame_done');epoch=get('po_epoch')
                early.append(dict(tick=get('po_ticks',2),epoch=epoch,raster_delta=(epoch-previous)&255));previous=epoch
            observation['early_updates']=early
            (out/'observation.json').write_text(json.dumps(observation,indent=2)+'\n')
            assert all(r['raster_delta']==1 for r in early),('Opening presentation pacing',early)
            bout=None
            if args.bout:
                trace=json.loads((entry.parent/'pose-trace.json').read_text());pacing=[]
                for row in trace[2:]:
                    apply_event(c,events,row['tick'])
                    until('po_round_update_complete');tick=get('po_ticks',2)
                    assert tick==row['tick'],('Update count',row,tick)
                    if row.get('fight_over'):
                        assert c.read(symbols['core']+995)[0]==4,('Terminal round phase',row);break
                    until('po_crowd_frame_done')
                    x=int.from_bytes(c.read(symbols['po_x']),'little',signed=True)
                    top=int.from_bytes(c.read(symbols['po_y'],2),'little',signed=True)
                    actual=(get('po_pose'),get('po_mac'),x,top)
                    assert actual==(row['pose'],row['mac'],row['x'],row['top']),('Native pose trace differs',row,actual)
                    epoch=get('po_epoch');pacing.append(dict(tick=tick,raster_delta=(epoch-previous)&255));previous=epoch
                    if tick%200==0:print('Round-two update',tick,'repeat/skip',sum(r['raster_delta']!=1 for r in pacing),flush=True)
                assert row.get('fight_over'),'Incomplete reference bout'
                assert all(r['raster_delta']==1 for r in pacing),[r for r in pacing if r['raster_delta']!=1]
                until('po_ui_scene_loaded');assert get('po_scene')==18;stage('result')
                bout=dict(updates=tick,native_pose_trace_exact=True,pacing=pacing,result_scene=18)
            observation.update(passed=True,ram_injection=True,core_checkpoint_injected=True,spi_ram_injection=False,
                complete_game=False,single_padded_uze=True,runtime_sidecars_required=False,first_fight_raster_exact=True,
                whole_bout=bout,
                input_script=events,
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),entry_sha256=hashlib.sha256(entry.read_bytes()).hexdigest())
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()==package['cartridge_sha256']
    (out/'validation.json').write_text(json.dumps(observation,indent=2)+'\n');print(json.dumps(observation,indent=2))


if __name__=='__main__':main()
