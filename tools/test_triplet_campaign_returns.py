"""Check every bundled round-return loader and its native movie deadlines.

Only a between-round core checkpoint is injected, after a genuine fight
update. Every asset is loaded by the unchanged cartridge, never injected.
These are transition component tests, not controller-only complete bouts.
"""
import argparse,hashlib,json,pickle,re,shutil,struct,subprocess,time,zlib
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource,original_frames
from test_triplet_hardware import Client

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--slow',action='store_true')
    p.add_argument('--collect-failures',action='store_true')
    args=p.parse_args();base=args.base.resolve();out=base/('returns-slow' if args.slow else 'returns-normal');out.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    cart=(base/'PUNCHOUT.UZE').read_bytes();_,s=load(base/'Playable.elf');native=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    source='#include <stddef.h>\n#include "PunchOutCore.h"\nvoid layout(void){__asm__(".set rf,%c0\\n.set round,%c1"::"n"(offsetof(PunchOutCore,round_flow)),"n"(offsetof(PunchOutCore,round)));}\n'
    layout=out/'layout.s'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-DPO_DIAGNOSTICS=0','-DPO_SPI_FIGHT_VM=1','-DPO_PACKED_BYTES=816',
        '-I'+str(ROOT/'default/training-runtime'),'-I'+str(ROOT/'kernel'),'-I'+str(base),'-DVIDEO_MODE=0',
        '-DVIDEO_MODE_PATH=PlayableMode','-DF_CPU=28636360UL','-S','-x','c','-o',str(layout),'-'],input=source,text=True,check=True)
    offsets={k:int(v) for k,v in re.findall(r'\.set (rf|round),(\d+)',layout.read_text())};assert len(offsets)==2
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    cases=[];port=20033 if args.slow else 20032
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(s[name],n),'little')
            def put(at,data):c.write('SRAM',at&4095,data)
            def until(name,check=True):
                at=s[name]//2
                if c.cmd('READ_REGS')['pc']&32767==at:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {at}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc']&32767==at,(name,c.cmd('READ_REGS'));return
                    if check:assert not get('po_error'),(name,get('po_error'),get('po_scene'))
                    time.sleep(.005)
                raise TimeoutError(name)
            def press(mask):c.cmd(f'SET_INPUT 0 {mask} 8');c.run(8);c.cmd('CLEAR_INPUT 0');c.run(4)
            def reads(commands):
                result=[]
                for start in range(0,len(commands),8):
                    batch=commands[start:start+8];c.wire.write(('\n'.join(batch)+'\n').encode());c.wire.flush()
                    for _ in batch:
                        reply=json.loads(c.wire.readline());assert reply.get('ok'),reply;result.append(bytes(reply['values']))
                return result
            v8_hud=struct.unpack_from('<H',resource(cart,0),32768+10)[0]>=42
            def check_rgb(frame,hud_override=None):
                table=b''.join(c.read(s['po_lines']+i,128) for i in range(0,384,128));pointers=[v<<1 for v in struct.unpack('<192H',table)]
                heads=reads([f'READ_MEM SPIRAM {at} 3' for at in pointers]);data=reads([f'READ_MEM SPIRAM {at+3} {h[1]}' for at,h in zip(pointers,heads)])
                pixels=bytearray()
                for h,row in zip(heads,data):
                    left,n,margin=h;assert n and left+n<=80;pixels+=bytes([margin])*left+row+bytes([margin])*(80-left-n)
                pal=b''.join(c.read(s['po_palette']+i,128) for i in range(0,768,128))
                rgb=lambda codes,palette:bytes(palette[ch*256+v] for v in codes for ch in range(3))
                expected=rgb(frame[1],frame[2])
                if hud_override is not None:
                    buf=bytearray(hud_override+expected[16*240:])
                    floor_shade=buf[53*240+4]
                    for y in range(48,53):
                        ro=y*240;buf[ro:ro+8]=bytes([floor_shade])*8;buf[ro+232:ro+240]=bytes([floor_shade])*8
                    bar_col=buf[5*240+82]
                    if bar_col:
                        for x0,x1 in ((80,128),(136,184)):
                            for x in range(x0,x1):
                                if buf[4*240+x]==bar_col and buf[3*240+x]==0:buf[4*240+x]=0
                    expected=bytes(buf)
                assert rgb(pixels,pal)==expected,('Native movie RGB differs',frame[0])
            until('po_ui_started',False);assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            until('po_ui_scene_loaded');c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');c.cmd('CLEAR_INPUT 0');c.run(4)
            for match in args.matches:
                assert get('po_scene')==14
                for _ in range((match-get('po_opponent'))%14):press(128)
                c.cmd('SET_INPUT 0 4 8');until('po_ui_fight_loaded');c.cmd('CLEAR_INPUT 0')
                for round_no in (2,3):
                    until('po_round_update_complete')
                    # A completed intermission, preserving this live match's
                    # remaining core state, enters the ordinary UI handler.
                    put(s['core']+offsets['rf'],bytes((3,1,0,round_no-1,0,0,0,1)))
                    put(s['core']+offsets['round'],bytes((round_no-1,)))
                    put(s['core']+4,b'\1');put(s['core']+28,b'\0')
                    until('po_ui_scene_loaded');index=(53 if round_no==2 else 67)+match;assert get('po_scene')==index
                    bundle=resource(native,index);movie=bundle[struct.unpack_from('<H',bundle,288)[0]*512:];frames,handoff=original_frames(movie)
                    hud_map=None
                    hud_path=ROOT/f'build/v8-assets/entrances/m{match:02}-r{round_no}.hud.bin'
                    if v8_hud and hud_path.exists():
                        hud_map=dict(pickle.loads(zlib.decompress(hud_path.read_bytes()))['frames'])
                    c.cmd('CLEAR_INPUT 0');c.run(4);c.cmd('SET_INPUT 0 8 8');until('po_movie_started');c.cmd('CLEAR_INPUT 0')
                    start=get('tm_start',2);check_rgb(frames[0],hud_map[frames[0][0]] if hud_map else None);samples=1;commits=[];violations=[]
                    for i,frame in enumerate(frames[1:],1):
                        until('po_movie_commit');age=(get('vsync_counter',2)-start)&65535;commits.append(age)
                        if age!=frame[0]:
                            violations.append(dict(kind='commit',expected=frame[0],actual=age))
                            assert args.collect_failures,('Commit deadline',match,round_no,frame[0],age,get('po_movie_late'))
                        if i in (len(frames)//2,len(frames)-1):check_rgb(frame,hud_map[frame[0]] if hud_map else None);samples+=1
                    until('po_movie_fight_ready');ready=(get('vsync_counter',2)-start)&65535
                    if ready!=handoff or get('po_movie_late'):
                        violations.append(dict(kind='handoff',expected=handoff,actual=ready,late=get('po_movie_late')))
                        assert args.collect_failures,('Handoff deadline',match,round_no,violations[-1])
                    until('sub_video_realtime');raster=(get('vsync_counter',2)-start)&65535
                    if raster!=handoff:
                        violations.append(dict(kind='raster',expected=handoff,actual=raster))
                        assert args.collect_failures,('Raster deadline',match,round_no,violations[-1])
                    previous=get('po_epoch');pacing=[]
                    for _ in range(3):
                        until('po_crowd_frame_done');epoch=get('po_epoch');pacing.append((epoch-previous)&255);previous=epoch
                    assert args.collect_failures or pacing==[1,1,1],('Return gameplay pacing',match,round_no,pacing)
                    case=dict(passed=not violations and pacing==[1,1,1],match=match,round=round_no,handoff=handoff,commits=commits,
                        native_rgb_frames=samples,live_updates=3,pacing=pacing,violations=violations)
                    cases.append(case);(out/'progress.json').write_text(json.dumps(cases,indent=2)+'\n');print({k:v for k,v in case.items() if k!='commits'},flush=True)
                # Real pause-menu return, then select the next opponent.
                press(4);assert get('po_pause')==1;press(128);assert get('po_pause')==2
                c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');c.cmd('CLEAR_INPUT 0');c.run(4);assert get('po_scene')==14
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert (base/'PUNCHOUT.UZE').read_bytes()==cart
    report=dict(passed=all(r['passed'] for r in cases),capacity=131072,slow=args.slow,core_checkpoint_injected=True,spi_ram_injection=False,
        all_returns=set(args.matches)==set(range(14)),cases=cases,cartridge_sha256=hashlib.sha256(cart).hexdigest(),
        elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Checked',len(cases),'round-return components; passed:',report['passed'],flush=True)
    assert report['passed'],'See complete round-return report'

if __name__=='__main__':main()
