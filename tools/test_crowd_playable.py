"""Force real playable poses through the crowd and verify every RGB pixel."""
from pathlib import Path
import argparse,hashlib,json,struct,time,os
from PIL import Image
import playable_probe as p
from build_crowd_assets import descriptors
R=Path(__file__).resolve().parents[1];P=R/'default/playable';O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',str(R/'default/crowd-playable')))
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('matches',nargs='*',type=int);parser.add_argument('--profile',action='store_true');parser.add_argument('--exercise',action='store_true');parser.add_argument('--joe-fall',action='store_true');parser.add_argument('--publication',action='store_true');args=parser.parse_args()
p.O=O;p.symbols.clear()
for line in (O/'symbols.txt').read_text().splitlines():
    a=line.split()
    if len(a) in (3,4):p.symbols[a[-1]]=int(a[0],16)&65535
from playable_probe import *
# These are linked breakpoint addresses. Loading the full disassembly is
# unnecessary here and makes live tests compete with the emulator for memory.
linked=symbols;start=linked['prepare']//2;done=linked['po_crowd_frame_done']//2
lookup=[bytes(v) for v in json.loads((P/'ring-spi-report.json').read_text())['lookup']]
results=[]
def put(name,data):
    if isinstance(data,int):data=bytes((data&255,))
    cmd(f'WRITE_MEM SRAM {symbols[name]&4095} '+' '.join(map(str,data)))
def until(target):
    cmd(f'RUN_TO {target}');deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        if cmd('GET_STATE')['paused']:return
        time.sleep(.005)
    raise RuntimeError(('Crowd breakpoint timed out',target,state()))
def spi(bank,address,n):
    return read_region('SPIRAM',bank*65536+address,n)
try:
 for match in args.matches or (6,):
    cmd('PAUSE');cmd('BREAK TEMP CLEAR');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0')
    cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');cmd('SET_INPUT 0 0 2')
    for _ in range(6):run(200)
    assert var('po_scene')==14,state()
    put('po_opponent',match);cmd('SET_INPUT 0 4 4');run(4);cmd('SET_INPUT 0 0 2');run(200)
    assert not var('po_error') and not var('po_loading') and not var('po_scene'),state()
    if args.exercise:
        ticks=var('po_ticks',2);sd=var('po_sd_reads',2)
        for mask in (256,0,17,0,64,0,128,0,32,0,8,0,1,0,272):
            cmd(f'SET_INPUT 0 {mask} 24');run(24)
            assert not var('po_error') and not var('po_scene'),state()
        elapsed=(var('po_ticks',2)-ticks)&65535
        assert abs(elapsed-360)<=10,('fight clock lost time',match,elapsed)
        assert var('po_sd_reads',2)==sd,('fight SD read',match)
        cmd('SET_INPUT 0 0 2')
        print('gameplay',match,elapsed,'ticks in 360 fields',flush=True)
    pf=(P/f'PF{match:02}.DAT').read_bytes();h=pf[12];base=struct.unpack_from('<I',pf,32)[0]-32768
    clean=b''.join(lookup[v] for v in (P/f'ring-spi-{match:02}.bin').read_bytes()[48*80:80*80])
    poses=sorted(set(pf[64:320])-{255});xmin,xmax=struct.unpack_from('<bb',pf,16)
    selected=[poses[0],poses[len(poses)//2],poses[-1]]
    cases=[(selected[0],48,xmin),(selected[1],64,(xmin+xmax)//2),(selected[0],48,xmin),
           (selected[2],72,xmax),(selected[1],32,xmin),(selected[2],-8,xmax),(selected[0],90,xmin)]
    if args.joe_fall and match==0:
        trajectory=json.loads((R/'default/crowd-playable/joe-fall-probe.json').read_text())
        cases+=list(dict.fromkeys((v['po_pose'],pf[14]+pf[13]+(v['po_y'] if v['po_y']<32768 else v['po_y']-65536),
                                  v['po_x'] if v['po_x']<128 else v['po_x']-256)
                                 for v in trajectory if v['po_phase']==1 and v['field']<193))
    sd=var('po_sd_reads',2)
    for index,(pose,top,x) in enumerate(cases):
        put('po_pause',0);until(start)
        put('po_pose',pose);put('po_x',x)
        put('po_y',((top-pf[14]-pf[13])&65535).to_bytes(2,'little'))
        if args.profile and index in (0,5):cmd('PROFILE CLEAR');cmd('PROFILE ON')
        before=var('vsync_counter',2)
        if args.publication:
            until(linked['po_crowd_vblank']//2);publication_epoch=var('po_epoch');publication_start=cmd('READ_REGS')['cycle']
        until(done);fields=(var('vsync_counter',2)-before)&65535
        if args.publication:
            publication_cycles=(cmd('READ_REGS')['cycle']-publication_start)&0xffffffff
            assert var('po_epoch')==publication_epoch,('body publication crossed video IRQ',match,pose,top,x,publication_cycles)
        if args.profile and index in (0,5):
            cmd('PROFILE OFF');samples=[]
            for address in range(0,32768,128):samples+=cmd(f'READ_PROFILE {address} 128')['samples']
            (O/f'crowd-profile-{match}-{index}.json').write_text(json.dumps(samples))
        put('po_pause',1)
        storage=symbols['po_storage'];cw=read(storage+536,16);front,resource=struct.unpack_from('<HH',cw)
        codes=spi(3,front,2560);assert min(codes)>=64,(match,index,min(codes),list(cw))
        palette=var('po_ring_palette')*256
        first=read(palette+64,192);second=read(palette-192,192);third=bytearray(read(320,192));shadow=read(storage+552,36)
        for hi in range(6):
            for lo in range(6):
                code=hi*16+lo
                if code>=64:third[code-64]=shadow[hi*6+lo]
        actual=bytes(v for code in codes for v in (first[code-64],second[code-64],third[code-64]))
        expected=bytearray(clean)
        off,n=struct.unpack_from('<HH',pf,320+pose*4)
        for sy,(low,high,flags) in enumerate(descriptors(pf[base+off:base+off+n],h)):
            y=top+sy
            if not 48<=y<80:continue
            address=low+256*high+((flags>>7)<<16)-32768;sx=(flags&127)+24+x
            for dx,value in enumerate(v for b in pf[address:address+32] for v in (b>>4,b&15)):
                if value and 0<=sx+dx<240:expected[(y-48)*240+sx+dx]=pf[48+value]
        differences=[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
        if differences:
            for name,raw in (('actual',actual),('expected',expected)):
                image=Image.new('RGB',(240,32));image.putdata([((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85) for v in raw]);image.save(O/f'crowd-{match}-{index}-{name}.png')
        assert not differences,(match,pose,top,x,list(cw),differences[:12])
        assert var('po_sd_reads',2)==sd and not var('po_error'),state()
        result=dict(match=match,pose=pose,top=top,x=x,fields=fields,hits=int.from_bytes(cw[4:6],'little'),misses=int.from_bytes(cw[6:8],'little'),pixels=7680)
        if args.publication:result['publication_cycles']=publication_cycles;result['publication_before_video_irq']=True
        results.append(result);print(result,flush=True)
        if index==0:
            run(3);cmd(f'SCREENSHOT {O/f"crowd-overlap-{match}.png"}')
        if index==3:
            cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
            first=var('first_render_line')-1;end=first+var('render_lines_count')
            for y in range(first,end,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,end-y)}')['rows']
            assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
            cmd('SCANLINE_PROFILE DISABLE');cmd(f'SCREENSHOT {O/f"crowd-live-{match}.png"}')
    heap=symbols['__heap_start'];gap=b''.join(read(a,min(128,0x1100-a)) for a in range(heap,0x1100,128))
    untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap))
    assert untouched>=80,('crowd stack margin',match,untouched)
    print('stack margin',match,untouched,flush=True)
finally:
 cmd('BREAK TEMP CLEAR');cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
report=dict(passed=True,cases=results,total_pixels=len(results)*7680,publication_checked=args.publication,joe_fall_trajectory=args.joe_fall,exercised_gameplay=args.exercise,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest(),scope='Forced playable poses at entry to presentation; full RGB crowd strip and live scanline checks. Not a full TAS replay.')
if args.exercise:(O/'crowd-exercise-validation.json').write_text(json.dumps(report,indent=2)+'\n')
if args.joe_fall:(O/'crowd-joe-fall-validation.json').write_text(json.dumps(report,indent=2)+'\n')
(O/'crowd-validation.json').write_text(json.dumps(report,indent=2));print(report)
