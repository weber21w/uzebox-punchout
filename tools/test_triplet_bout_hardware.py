"""Run a neutral bout with actual core, sound, HUD and two-bank rendering."""
import argparse,hashlib,json,shutil,struct,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from test_triplet_hardware import Client
from triplet_hardware_fixture import fixture,ROOT
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels

OUT=ROOT/'build/triplet-bout-hardware'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--match',type=int,default=11);parser.add_argument('--limit',type=int,default=1200)
    parser.add_argument('--port',type=int,default=19884)
    parser.add_argument('--profile-step',type=int)
    parser.add_argument('--seed-count-heads',action='store_true')
    parser.add_argument('--seeded-assets',action='store_true')
    args=parser.parse_args();OUT=args.out.resolve()
    (OUT/'validation.json').unlink(missing_ok=True)
    sd=OUT/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    shutil.copyfile(OUT/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
    assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    config=OUT/'hardware.cfg'
    config.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(OUT/'Playable.elf')
    metadata=json.loads((ROOT/'default/training-runtime/mac-animation.json').read_text())['poses']
    mac_rows=json.loads((ROOT/'default/training-runtime/mac-descriptors.json').read_text())
    executable='/home/datastream/dev/cuzebox-ex/cuzebox'
    with subprocess.Popen([executable,'--headless','--paused','--unthrottled','--api-port',str(args.port),
        '--config',str(config),str(sd/'PUNCHOUT.UZE')],cwd=OUT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(args.port,process)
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
                    (OUT/'stage-profile.json').write_text(json.dumps(stages,indent=2)+'\n')
                until('po_driver_idle');elapsed=(c.cmd('READ_REGS')['cycle']-start)&0xffffffff
                c.cmd('STEP_INTO');return elapsed
            def read_spi(at,n):
                return b''.join(bytes(c.cmd(f'READ_MEM SPIRAM {at+i} {min(128,n-i)}')['values']) for i in range(0,n,128))
            c.run(300);assert get('po_driver_ready')==1
            assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            for match in (args.match,):
                c.write('SRAM',symbols['render_lines_count']&4095,b'\0');c.run(2)
                raw,spans,case=fixture(symbols,'triplet',match,0)
                if args.seeded_assets:raw=(ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin').read_bytes()
                source_image_sha256=hashlib.sha256(raw).hexdigest()
                image=bytearray(raw);first=len(metadata)*4
                for i,(row,_) in enumerate(mac_rows):
                    pointer=symbols['po_mac_row_'+str(row)]//2
                    image[first+i]=pointer&255;image[first+len(mac_rows)+i]=pointer>>8
                c.write('SPIRAM',0,image)
                for at,data in spans:c.write('SRAM',at,data)
                put('po_opponent',match)
                extra=struct.unpack_from('<I',image,32768+36)[0]
                c.write('SRAM',symbols['po_triplet_inverse']&4095,image[extra+329:extra+393])
                put('po_enabled',0);request(2)
                seeds=[]
                if args.seed_count_heads:
                    assert match==11,'The current experimental seed fixture is Sandman only'
                    native=resource((ROOT/'default/PUNCHOUT.UZE').read_bytes(),match);height=native[12]
                    for slot,pose in enumerate((0,1,2,3,33)):
                        top=31;x=0
                        expected,_,seed_case=fixture(symbols,'triplet',match,pose,top,x)
                        sprite=pose_pixels(native,pose);bounds=bytearray(64);payload=bytearray()
                        for row in range(32):
                            sy=row+48-top;left=count=0
                            if 0<=sy<height:
                                packed=sprite[sy*32:sy*32+32];begin=0;end=32
                                while begin<end and not packed[begin]:begin+=1
                                while end>begin and not packed[end-1]:end-=1
                                if end>begin:
                                    sx=sprite[height*32+sy]+24+x+begin*2
                                    left=sx//3;right=min(sx+(end-begin)*2,240);count=(right+2)//3-left
                            bounds[row*2:row*2+2]=bytes((left,count))
                            payload.extend(expected[122880+row*80+left:122880+row*80+left+count])
                        head=bytes((165,pose,x,top,0,seed_case['profile'],0,128))
                        packet=head+bounds+payload;assert len(packet)<=1024
                        c.write('SPIRAM',33280+slot*1024,packet.ljust(1024,b'\0'))
                        seeds.append(dict(pose=pose,top=top,x=x,slot=slot,bytes=len(packet)))
                # Bake the first gameplay update while scanout is disabled,
                # as the eventual handoff loader must do before enabling it.
                request(3);assert get('po_ticks',2)==1 and not get('po_error')
                put('po_enabled',1);put('first_render_line',31);put('render_lines_count',192);c.run(4)
                put('po_driver_limit',args.profile_step-1 if args.profile_step else args.limit,2);put('po_missed',0,2);put('po_driver_max_gap',0)
                put('po_driver_stall_count',0);put('po_driver_last_epoch',get('po_epoch'))
                elapsed=request(5)
                if args.profile_step:elapsed+=request(3,True)
                assert not get('po_error'),get('po_error')
                start=symbols['__heap_start']&4095;guard=c.read(start,4096-start)
                stack_guard=next((i for i,v in enumerate(guard) if v!=165),len(guard))
                assert stack_guard>=32,('stack guard',stack_guard)
                phase=get('po_phase');tick=get('po_ticks',2)
                events=read_spi(31232+394,get('po_driver_stall_count')*6) if get('po_driver_stall_count') else b''
                stalls=[dict(tick=events[i]|events[i+1]<<8,fields=events[i+2],pose=events[i+3],mac=events[i+4],phase=events[i+5]) for i in range(0,len(events),6)]
                cache=[]
                for slot in range(8):
                    head=read_spi(33280+slot*1024,8)
                    if head[0]==165:
                        cache.append(dict(slot=slot,pose=head[1],x=int.from_bytes(head[2:3],'little',signed=True),
                            top=int.from_bytes(head[3:5],'little',signed=True),profile=head[5],stamp=head[6]))
                print('bout',dict(match=match,ticks=tick,phase=phase,missed=get('po_missed',2)),flush=True)
                picture=OUT/'bout-end.png';c.cmd(f'SCREENSHOT {picture}')
                report=dict(passed=True,diagnostic_only=True,gameplay=False,capacity=131072,
                    match=match,updates=tick,live_updates=tick-1,phase=phase,limit=args.limit,
                    round=c.read(symbols['core']+6)[0],mac_health=get('po_health'),opponent_health=get('po_opp_health'),
                    missed_fields=get('po_missed',2),max_gap=get('po_driver_max_gap'),cycles=elapsed,
                    complete_bout=phase==4,stalls=stalls,
                    cache=cache,
                    experimental_seed_fixture=seeds,
                    baked_seed_assets=args.seeded_assets,
                    source_image_sha256=source_image_sha256,
                    stack_guard_at_least=stack_guard,core_and_native_audio_connected=True,
                    field_469_handoff_verified=False,whole_bout_pacing_verified=False)
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    report.update(elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'src/TripletPrepare.inc',ROOT/'tools/build_triplet_bout_hardware.py')})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
