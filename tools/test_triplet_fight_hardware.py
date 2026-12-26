"""Exercise paired C fight preparation on two-bank hardware, without a loader."""
import argparse,hashlib,json,shutil,struct,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from test_triplet_hardware import Client
from triplet_hardware_fixture import fixture,ROOT

OUT=ROOT/'build/triplet-fight-hardware'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--profile',action='store_true')
    args=parser.parse_args();OUT=args.out.resolve()
    if args.profile:(OUT/'profile.jsonl').unlink(missing_ok=True)
    (OUT/'validation.json').unlink(missing_ok=True)
    sd=OUT/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    shutil.copyfile(OUT/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
    assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    config=OUT/'hardware.cfg'
    config.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(OUT/'Playable.elf');results=[];updates=[];stack_guard=0
    metadata=json.loads((ROOT/'default/training-runtime/mac-animation.json').read_text())['poses']
    mac_rows=json.loads((ROOT/'default/training-runtime/mac-descriptors.json').read_text())
    executable='/home/datastream/dev/cuzebox-ex/cuzebox'
    with subprocess.Popen([executable,'--headless','--paused','--unthrottled','--api-port','19882',
        '--config',str(config),str(sd/'PUNCHOUT.UZE')],cwd=OUT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(19882,process)
        try:
            def put(name,value,n=1):c.write('SRAM',symbols[name]&4095,int(value).to_bytes(n,'little',signed=value<0))
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        pc=c.cmd('READ_REGS')['pc'];assert pc&32767==address,(name,pc,address);return
                    time.sleep(.005)
                raise TimeoutError(name)
            def request(value,profile=False):
                put('po_driver_request',value);until('po_driver_begin');start=c.cmd('READ_REGS')['cycle']
                if profile:
                    stages=[]
                    for name in ('po_driver_begin','po_driver_core_done','po_driver_position_done','po_driver_hud_done',
                        'po_prepare_pose_ready','po_prepare_opponent_done','po_prepare_crowd_done','po_prepare_mac_done','po_prepare_published'):
                        if name!='po_driver_begin':until(name)
                        stages.append(dict(name=name,cycle=c.cmd('READ_REGS')['cycle'],epoch=get('po_epoch')))
                    print('stages',json.dumps(stages),flush=True)
                    (OUT/'profile.jsonl').open('a').write(json.dumps(stages)+'\n')
                until('po_driver_done');elapsed=(c.cmd('READ_REGS')['cycle']-start)&0xffffffff
                c.cmd('STEP_INTO');return elapsed
            def read_spi(at,n):
                return b''.join(bytes(c.cmd(f'READ_MEM SPIRAM {at+i} {min(128,n-i)}')['values']) for i in range(0,n,128))
            c.run(300);assert get('po_driver_ready')==1
            assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            matrix=((0,64,0),(20,32,-9),(40,64,24))
            for live,pose,top,x in ((live,*case) for live in (False,True) for case in matrix):
                c.write('SRAM',symbols['render_lines_count']&4095,b'\0');c.run(2)
                raw,spans,case=fixture(symbols,'triplet',11,pose,top,x)
                image=bytearray(raw);first=len(metadata)*4
                for i,(row,_) in enumerate(mac_rows):
                    pointer=symbols['po_mac_row_'+str(row)]//2
                    image[first+i]=pointer&255;image[first+len(mac_rows)+i]=pointer>>8
                c.write('SPIRAM',0,image)
                for at,data in spans:c.write('SRAM',at,data)
                extra=struct.unpack_from('<I',image,32768+36)[0]
                c.write('SRAM',symbols['po_triplet_inverse']&4095,image[extra+329:extra+393])
                put('po_enabled',0);request(2)
                put('po_pose',pose);put('po_x',x);put('po_y',top-image[32781]-image[32782],2)
                put('po_enabled',int(live));put('first_render_line',31);put('render_lines_count',192 if live else 0)
                epoch_before=get('po_epoch')
                elapsed=request(1);front=get('po_command_front',2);crowd_front=get('po_crowd_front',2)
                for offset in (0,512):
                    actual=read_spi(65536+front+offset,456)
                    expected=image[128128+offset:128128+offset+456]
                    assert actual==expected,(case,'commands',offset,next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),None))
                assert read_spi(65536+crowd_front,2560)==image[122880:125440],(case,'crowd')
                assert not get('po_error'),(case,get('po_error'))
                assert read_spi(128128,1024)==image[128128:129152],(case,'front overwritten')
                results.append(dict(**case,video_enabled=live,cycles=elapsed,front=front,crowd_front=crowd_front,
                    epoch_changes=(get('po_epoch')-epoch_before)&255));print(results[-1],flush=True)
                if live and pose==0:
                    c.run(4);picture=OUT/'prepared-sandman.png';c.cmd(f'SCREENSHOT {picture}')
                    hardware=json.loads((ROOT/'build/triplet-hardware/hardware-validation.json').read_text())
                    index=next(i for i,v in enumerate(hardware['cases']) if all(v[k]==case[k] for k in ('match','pose','top','x','mac_pose')))
                    original=Image.open(ROOT/f'build/triplet-hardware/native/held-{index:02}-11.png').convert('RGB')
                    actual=Image.open(picture).convert('RGB');difference=ImageChops.difference(original,actual)
                    if difference.getbbox():difference.save(OUT/'prepared-difference.png')
                    assert difference.getbbox() is None,('capture differs',difference.getbbox())
                    for step in range(240):
                        # A separate press every 48 updates lets the preceding
                        # animation finish. Grant stars only for this fixture.
                        if step==192:request(4)
                        sequence=(0x80,0x40,0x88,0x48,0x10)
                        held=sequence[step//48] if 8<=step%48<16 else 0
                        put('po_driver_input',held)
                        before=get('po_ticks',2);epoch_before=get('po_epoch');cycles=request(3,args.profile and step in (1,4,5,8,9,10,38,39,44))
                        assert get('po_ticks',2)==before+1 and not get('po_error'),('core update',step,get('po_error'))
                        update=dict(step=step,tick=before+1,input=held,cycles=cycles,epoch_changes=(get('po_epoch')-epoch_before)&255,
                            action=get('po_action'),phase=get('po_phase'),mac_health=get('po_health'),opponent_health=get('po_opp_health'),
                            pose=get('po_pose'),mac=get('po_mac'))
                        updates.append(update)
                        if step%30==0:print('live update',update,flush=True)
                    actions={v['action'] for v in updates};assert {5,6,7,8,9}<=actions,actions
                    assert all(v['epoch_changes']==1 for v in updates[1:]),[(v['step'],v['epoch_changes']) for v in updates[1:] if v['epoch_changes']!=1]
                    start=symbols['__heap_start']&4095
                    guard=c.read(start,4096-start)
                    stack_guard=next((i for i,v in enumerate(guard) if v!=165),len(guard))
                    assert stack_guard>=32,('stack guard',stack_guard)
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    report=dict(passed=True,diagnostic_only=True,gameplay=False,capacity=131072,cases=results,
        paired_c_preparation_verified=True,core_updates_verified=False,field_469_handoff_verified=False,
        smoke_core_updates=len(updates),updates=updates,
        five_punch_actions_exercised=True,star_fixture_granted=True,stack_guard_at_least=stack_guard,
        steady_update_cadence_verified=True,steady_updates=len(updates)-1,steady_missed_fields=0,
        whole_bout_pacing_verified=False,elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'src/TripletPrepare.inc',ROOT/'tools/build_triplet_fight_hardware.py')})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
