"""Exercise campaign entrances with controller input and no memory injection."""
import argparse,hashlib,json,re,shutil,struct,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient
from probe_128k_round_buffers import resource
from triplet_first_movie import original_frames
from avr_tools import tool

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign')
    p.add_argument('--match',type=int,default=11);p.add_argument('--slow',action='store_true')
    p.add_argument('--bout',action='store_true');p.add_argument('--guard',action='store_true')
    p.add_argument('--profile-commits',action='store_true')
    args=p.parse_args();base=args.base.resolve();assert 0<=args.match<14
    out=base/('campaign-slow' if args.slow else 'campaign-normal')/f'm{args.match:02}';out.mkdir(parents=True,exist_ok=True)
    sd=out/'sd';sd.mkdir(exist_ok=True);(out/'validation.json').unlink(missing_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    package=json.loads((base/'package.json').read_text());_,symbols=load(base/'Playable.elf')
    layout=out/'core-layout.s'
    source='#include <stddef.h>\n#include "PunchOutCore.h"\nvoid layout(void){__asm__(".set campaign_flow,%c0"::"n"(offsetof(PunchOutCore,round_flow)));}\n'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-DPO_DIAGNOSTICS=0','-DPO_SPI_FIGHT_VM=1','-DPO_PACKED_BYTES=816',
        '-I'+str(ROOT/'default/training-runtime'),'-I'+str(ROOT/'kernel'),'-I'+str(base),
        '-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-DF_CPU=28636360UL',
        '-S','-x','c','-o',str(layout),'-'],input=source,text=True,check=True)
    flow_offset=int(re.search(r'\.set campaign_flow,(\d+)',layout.read_text())[1])
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    frames,handoff=original_frames(resource((ROOT/'default/PUNCHOUT.UZE').read_bytes(),82+args.match))
    # Parse actual commit deadlines from the packaged movie stream (superset of default when extra 60fps frames are added)
    rm=resource((base/'PUNCHOUT.UZE').read_bytes(),82+args.match)
    spi=rm[1024:1024+131072];hdr=spi[11764:11764+40]
    fifo,fbank,fsize,slen=struct.unpack_from('<HBHI',hdr,16)
    stream=spi[(fbank<<16)+fifo:(fbank<<16)+fifo+fsize]+rm[1024+131072:]
    expected_dues=[];sp=0
    while sp<slen:
        d=struct.unpack_from('<H',stream,sp)[0];sp+=2
        while True:
            tag=stream[sp]
            if tag in (0,255):
                sp+=1
                if tag==0:expected_dues.append(d)
                else:assert d==handoff,(d,handoff)
                break
            elif (tag&127)==82:sp+=6
            elif tag==128:sp+=4+stream[sp+1]
            else:sp+=3+(tag&127)
        if tag==255:break
    assert set(due for due,_,_ in frames[1:]).issubset(set(expected_dues))
    port=20021 if args.slow else 20020;stages=[]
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
                    if check:assert not get('po_error'),(name,get('po_error'),get('po_scene'),get('po_age',2))
                    time.sleep(.01)
                raise TimeoutError((name,get('po_error'),get('po_scene'),get('po_age',2)))
            def stage(name):
                row=dict(name=name,scene=get('po_scene'),field=c.cmd('GET_STATE')['frame'],counter=get('vsync_counter',2),epoch=get('po_epoch'))
                stages.append(row);print(row,flush=True)
            until('po_ui_started',False);assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            until('po_ui_scene_loaded');assert get('po_scene')==81
            c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');assert get('po_scene')==14
            c.cmd('CLEAR_INPUT 0');c.run(4)
            steps=args.match if args.match<=7 else 14-args.match;direction=128 if args.match<=7 else 64
            for _ in range(steps):
                c.cmd(f'SET_INPUT 0 {direction} 8');c.run(8);c.cmd('CLEAR_INPUT 0');c.run(4)
            assert get('po_opponent')==args.match;stage('title')
            route=[]
            if args.match in (2,6,12):route.append(110+(0 if args.match==2 else 1 if args.match==6 else 2))
            route.append(39+args.match)
            for expected in route:
                c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded')
                assert get('po_scene')==expected,(expected,get('po_scene'));stage('title_bout' if expected>=110 else 'profile')
                c.cmd('CLEAR_INPUT 0');c.run(4)
            c.cmd('SET_INPUT 0 8 8')
            until('po_movie_started');c.cmd('CLEAR_INPUT 0');stage('movie')
            assert get('po_scene')==82+args.match and get('po_buffered')==3
            start=get('tm_start',2);commits=[]
            for due in expected_dues:
                if args.profile_commits:
                    until('tm_map');print(dict(due=due,stage='map_begin',age=(get('vsync_counter',2)-start)&65535,
                        phase=get('sync_phase'),pulse=get('sync_pulse'),cycle=c.cmd('READ_REGS')['cycle']),flush=True)
                until('po_movie_commit');age=(get('vsync_counter',2)-start)&65535
                if args.profile_commits:print(dict(due=due,stage='map_end',age=age,
                    phase=get('sync_phase'),pulse=get('sync_pulse'),cycle=c.cmd('READ_REGS')['cycle']),flush=True)
                commits.append(age);assert age==due,('commit deadline',due,age,get('po_movie_late'))
            until('po_movie_fight_ready');stage('fight_ready')
            assert (get('vsync_counter',2)-start)&65535==handoff
            assert not get('po_scene') and not get('po_movie_late')
            until('sub_video_realtime');stage('first_fight_raster')
            assert (get('vsync_counter',2)-start)&65535==handoff
            for _ in range(3):until('po_prepare_published')
            c.cmd('SCREENSHOT_SETTINGS PRESET RAW');c.cmd(f'SCREENSHOT {out/"opening-fight.png"}')
            stage('live');assert get('po_ticks',2)>0 and not get('po_error')
            bout=None
            if args.bout:
                if args.guard:c.cmd('SET_INPUT 0 32 100000')
                updates=[];previous=get('po_epoch')
                for _ in range(20000):
                    until('po_round_update_complete')
                    flow=c.read(symbols['core']+flow_offset,6)
                    if flow[0]==4 or flow[0]==3 and not flow[5]:
                        until('po_ui_scene_loaded');stage('after_bout');break
                    until('po_crowd_frame_done')
                    epoch=get('po_epoch');tick=get('po_ticks',2)
                    row=dict(tick=tick,epoch=epoch,raster_delta=(epoch-previous)&255,
                        pose=get('po_pose'),mac=get('po_mac'),phase=get('po_phase'))
                    updates.append(row);previous=epoch
                    if tick%200==0:print('Bout update',tick,'repeated/skipped',sum(r['raster_delta']!=1 for r in updates),flush=True)
                else:raise AssertionError('Bout did not reach a campaign scene')
                bout=dict(updates=updates,missed_presentations=[r for r in updates if r['raster_delta']!=1],
                    next_scene=get('po_scene'),last_tick=get('po_ticks',2),guard=args.guard)
                (out/'bout-observation.json').write_text(json.dumps(bout,indent=2)+'\n')
                assert not bout['missed_presentations'],('Bout presentation pacing',bout['missed_presentations'][:20])
            result=dict(passed=True,capacity=131072,ram_injection=False,compiled_entry_fixture=False,complete_game=False,
                match=args.match,round=1,slow=args.slow,commits=commits,expected_handoff=handoff,
                late=get('po_movie_late'),ticks=get('po_ticks',2),missed=get('po_missed',2),stages=stages,
                bout=bout,
                cartridge_sha256=package['cartridge_sha256'],elf_sha256=package['elf_sha256'],
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    (sd/'PUNCHOUT.UZE').unlink(missing_ok=True)
    assert hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()==package['cartridge_sha256']
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
