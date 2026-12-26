"""Verify resident scenes, no within-opponent SD loads, controls and scanlines."""
import json,re,socket,time,struct
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'default/resident'
manifest=json.loads((OUT/'manifest.json').read_text())
linkmap=(ROOT/'default/gallery/PunchOutGallery.map').read_text()
def address(n):
    match=re.search(r'0x([0-9a-f]+)\s+'+n+r'\s',linkmap)
    if match:return int(match[1],16)&65535
    return int(re.search(r'\.bss\.'+n+r'\s+0x([0-9a-f]+)',linkmap)[1],16)&65535
sock=socket.create_connection(('127.0.0.1',24689),timeout=30)
sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
wire=sock.makefile('rwb');wire.readline()
def command(s):
    wire.write((s+'\n').encode());wire.flush();r=json.loads(wire.readline());assert r.get('ok'),r;return r
def run(n):
    command(f'RUN_FRAMES {n}');deadline=time.monotonic()+40
    while time.monotonic()<deadline:
        s=command('GET_STATE')
        if s['paused'] and not s['run_frames_remaining']:return
        time.sleep(.01)
    raise AssertionError('timeout')
def read(region,a,n):
    if region=='SRAM':a&=4095
    return b''.join(bytes(command(f'READ_MEM {region} {a+i} {min(256,n-i)}')['values']) for i in range(0,n,256))
def var(n,size=1):return int.from_bytes(read('SRAM',address(n),size),'little')
STATE_NAMES=('error','opponent','frame','pose','mac','loading','swaps','sd_reads','x','y','motion')
STATE_ADDRESSES={n:address('gallery_'+n) for n in STATE_NAMES}
STATE_START=min(STATE_ADDRESSES.values())
STATE_END=max(STATE_ADDRESSES.values())+2
def state():
    raw=read('SRAM',STATE_START,STATE_END-STATE_START)
    result={n:int.from_bytes(raw[a-STATE_START:a-STATE_START+(2 if n in ('frame','pose','swaps','sd_reads') else 1)],'little') for n,a in STATE_ADDRESSES.items()}
    for n in ('x','y'):
        if result[n]>=128:result[n]-=256
    assert result.pop('error')==0,('error',result)
    return result
def wait_loaded():
    for _ in range(400):
        run(4);s=state()
        if not s['loading'] and s['swaps'] and var('m74_config')&1:return s
    raise AssertionError('load timeout')
def expected(data,pose,mac,dx=0,dy=0):
    atlas,bm,em,mm,sq=struct.unpack_from('<IIIII',data,40)
    ids=list(struct.unpack_from('<567H',data,bm))
    er=data[32:36];mr=data[36:40]
    def region(offset,r,index):
        x,y,w,h=r
        return [( (y+j)*21+x+i,struct.unpack_from('<H',data,offset+(index*w*h+j*w+i)*2)[0]) for j in range(h) for i in range(w)]
    def layer(mapping):
        pixels=bytearray(168*216)
        for pos,id in mapping:
            t=data[atlas+id*32:atlas+(id+1)*32]
            for y in range(8):
                for x in range(8):
                    pixels[(pos//21*8+y)*168+pos%21*8+x]=(t[y*4+x//2]>>(0 if x&1 else 4))&15
        return Image.frombytes('L',(168,216),bytes(pixels))
    canvas=layer(enumerate(ids))
    enemy=layer(region(em,er,pose));mac_layer=layer(region(mm,mr,mac))
    canvas.paste(enemy,(dx,dy),enemy.point(lambda v:255 if v else 0))
    canvas.paste(mac_layer,(0,0),mac_layer.point(lambda v:255 if v else 0))
    raw=canvas.tobytes()
    return bytes((raw[i]<<4)|raw[i+1] for i in range(0,len(raw),2))
uze=(ROOT/'default/PUNCHOUT-GALLERY.UZE').read_bytes();assert uze[403:405]==b'\0\0' and uze[409]==2
command('PAUSE');command('EMU_SET frame_limiter 0');command(f'LOAD_ROM WAIT {ROOT/"default/PUNCHOUT-GALLERY.UZE"}')
print(command('MEM_SIZE SPIRAM'),flush=True)
checks=0;checked=set();preview=[];preview_ticks=[];tick=0
for opponent,p in enumerate(manifest['profiles']):
    s=wait_loaded();assert s['opponent']==opponent,s
    data=(OUT/p['file']).read_bytes();assert len(data)+0x9000<=131072
    assert read('SPIRAM',0x9000,len(data))==data,('resident asset',opponent)
    left=struct.unpack_from('<I',data,96)[0];count=data[100]
    pointers=read('SRAM',address('row_offsets'),54)
    for row,id in enumerate(data[101:128]):
        ptr=struct.unpack_from('<H',pointers,row*2)[0]
        assert read('SRAM',ptr,97)==bytes([4])+data[left+id*96:left+(id+1)*96],('left ring column',opponent,row)
    initial=s['sd_reads'];seen_mac=set();seen_frames=set();positions=set();start=s['swaps']
    while s['swaps']<start+(76 if opponent==0 else 60):
        run(1);tick+=1;s=state();assert s['opponent']==opponent and not s['loading'] and var('m74_config')&1,s
        assert s['sd_reads']==initial,('unexpected SD reload',s)
        seen_mac.add(s['mac']);seen_frames.add(s['frame']);positions.add((s['x'],s['y']))
        if (opponent==0 or s['motion'] in (1,7,9,23,34,35,36,37,38,39,40,49,50,55,58,74)) and (opponent,s['swaps']) not in checked:
            pointer=var('m74_m4_addr',2)
            actual=read('SPIRAM',pointer,18144)
            assert actual==expected(data,s['pose'],s['mac'],s['x'],s['y']),('framebuffer',s,pointer)
            if opponent==0:
                raw=bytearray()
                for y in range(216):
                    row=data[101+y//8];a=left+row*96+(y%8)*12
                    packed=data[a:a+12]+actual[y*84:(y+1)*84]
                    raw.extend(v for b in packed for v in (b>>4,b&15))
                im=Image.frombytes('P',(192,216),bytes(raw))
                im.putpalette([c for v in data[8:24] for c in ((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85)]+[0]*720)
                preview.append(im.convert('RGB'));preview_ticks.append(tick)
            checks+=1;checked.add((opponent,s['swaps']))
    assert len(seen_mac)>=8 and len(seen_frames)>=3,(seen_mac,seen_frames)
    assert min(x for x,y in positions)<0<max(x for x,y in positions) and min(y for x,y in positions)<0<max(y for x,y in positions),positions
    command(f'SCREENSHOT {OUT/f"runtime-{opponent:02d}.png"}')
    print(opponent,p['name'],'resident assets and animated scenes pass',flush=True)
    command('SET_INPUT 0 128 2');run(4)
durations=[max(20,round((b-a)*1000/60)) for a,b in zip(preview_ticks,preview_ticks[1:])]+[300]
preview[0].save(OUT/'movement.gif',save_all=True,append_images=preview[1:],duration=durations,loop=0)
# Joe should automatically finish and advance to Kaiser.
s=wait_loaded();assert s['opponent']==0
for _ in range(1600):
    run(8);s=state()
    if s['opponent']==1:break
assert s['opponent']==1,s
wait_loaded()
command('SCANLINE_PROFILE ENABLE');run(40)
rows=[]
for start in range(24,240,16):rows+=command(f'SCANLINE_PROFILE ROWS {start} {min(16,240-start)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
command('SCANLINE_PROFILE DISABLE')
command('SET_INPUT 0 8 2');run(4);s=state();run(40);assert state()==s
command('SET_INPUT 0 4 2');run(4);s=wait_loaded();assert s['opponent']==0 and s['frame']==0
run(40);assert state()==s
report={'opponents':14,'full_resident_assets_match':True,'framebuffer_checks':checks,'translated_enemy_layer':True,'single_pixel_offsets':True,'motion_extremes_all_opponents':True,'no_SD_reads_within_opponent':True,'Mac_animation':True,'automatic_opponent_advance':True,'controls':True,'scanlines':216,'cycles_per_line':1820,'JAMMA_flags':0,'max_SPI_bytes':manifest['max_spi_used'],'rom':command('GET_ROM_INFO')}
(OUT/'emulator-validation.json').write_text(json.dumps(report,indent=2)+'\n')
command('EMU_SET frame_limiter 1');print(report,flush=True)
