"""Verify all real-time opponent assets and exercise the 14-profile AVR loop.

Requires the isolated cuZebox API at localhost:19001. Never touches other ports.
"""
from realtime_probe import *
import struct,os
from PIL import Image
manifest=json.loads((OUT/'manifest.json').read_text());profiles=manifest['profiles']
W,H=192,232

def layer(data,offset,rect,index):
 atlas=struct.unpack_from('<I',data,40)[0];x,y,w,h=rect;out=bytearray(W*216)
 for j in range(h):
  for i in range(w):
   tile=struct.unpack_from('<H',data,offset+2*(index*w*h+j*w+i))[0]
   for py in range(8):
    for px in range(8):out[((y+j)*8+py)*W+24+(x+i)*8+px]=(data[atlas+tile*32+py*4+px//2]>>(4 if px%2==0 else 0))&15
 return out
joe=(ROOT/'default/resident/PO00.DAT').read_bytes();macpal=joe[8:24]
_,bm,_,mm,_=struct.unpack_from('<5I',joe,40)
base=layer(joe,bm,(0,0,21,27),0);left=struct.unpack_from('<I',joe,96)[0]
for y in range(216):
 for x in range(24):base[y*W+x]=(joe[left+joe[101+y//8]*96+y%8*12+x//2]>>(4 if x%2==0 else 0))&15
base=bytes(macpal[v] for v in base)+bytes([manifest['blue']])*W*16
macs=[layer(joe,mm,joe[36:40],p) for p in (0,1,2,3,5,6,7,8,9)]
enemies=[];palettes=[];asset_checks=0
for i,p in enumerate(profiles):
 data=(ROOT/f'default/resident/PO{i:02d}.DAT').read_bytes();pal=data[8:24];palettes.append(pal)
 em=struct.unpack_from('<I',data,48)[0];poses=[layer(data,em,data[32:36],k) for k in range(p['poses'])];enemies.append(poses)
 packed=(OUT/p['file']).read_bytes();assert len(packed)<=131072
 for k,pose in enumerate(poses):
  for row in range(p['height']):
   at,x=struct.unpack_from('<HB',packed,512+(k*p['height']+row)*3);at*=8
   y=p['ymin']+row;raw=pose[y*W:(y+1)*W]
   assert all(not v for v in raw[:x]) and all(not v for v in raw[x+p['width']:])
   expected=bytes(pal[v] if v else manifest['floors'][i] for v in raw[x:x+p['width']])
   assert packed[at:at+p['width']]==expected,(i,k,row)
   for dx in p['xrange']:assert 32<=x+dx<=120 and x+dx+p['width']<=184
   asset_checks+=1
 assert p['ymin']+p['ybase']-p['yrange']>=81
 assert p['ymin']+p['height']-1+p['ybase']+p['yrange']<232
print('All asset rows and motion bounds verified:',asset_checks,flush=True)

names=('ticks','age','sd_reads','pose','mac','x','y','mac_x','mac_y','error','enabled','loading','opponent')
def state():
 s={n:var('po_'+n,2 if n in ('ticks','age','sd_reads') else 1) for n in names}
 for n in ('x','y','mac_x','mac_y'):
  if s[n]>=128:s[n]-=256
 assert not s['error'],s
 return s

def expected(s):
 i=s['opponent'];p=profiles[i];out=bytearray([manifest['floors'][i]])*(W*H)
 for y in range(216):
  for x in range(W):
   v=enemies[i][s['pose']][y*W+x];tx,ty=x+s['x'],y+p['ybase']+s['y']
   if v:
    assert 0<=tx<W and 80<=ty<H
    out[ty*W+tx]=palettes[i][v]
 for y in range(216):
  for x in range(W):
   v=macs[s['mac']][y*W+x];tx,ty=x+s['mac_x'],y+s['mac_y']
   if v:
    assert 32<=tx<184 and 80<=ty<H
    out[ty*W+tx]=macpal[v]
 return out

def stop_at(label):
 cmd('STEP_INTO');cmd(f'RUN_TO {addr(label)//2}');deadline=time.monotonic()+10
 while time.monotonic()<deadline:
  if cmd('GET_STATE')['paused']:return cmd('READ_REGS')['regs']
  time.sleep(.001)
 raise AssertionError('breakpoint timeout')

cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {os.environ.get("PO_TEST_ROM",ROOT/"default/PUNCHOUT.UZE")}')
loading_checks=0
for _ in range(600):
 run(1);s=state()
 if s['loading']:assert var('render_lines_count')==0;loading_checks+=1
 if s['enabled'] and not s['loading']:break
else:raise AssertionError('startup timeout')
checks=0;timing_rows=0;preview=[];seen_poses={i:set() for i in range(14)};motion={i:set() for i in range(14)}
for opponent,p in enumerate(profiles):
 s=state();assert s['opponent']==opponent,s
 assert read('SPIRAM',0,p['bytes'])==(OUT/p['file']).read_bytes()
 initial=s['sd_reads']
 for target in (20,170,320):
  while s['age']<target:
   run(1);s=state();assert s['opponent']==opponent and s['sd_reads']==initial,s
   seen_poses[opponent].add(s['pose']);motion[opponent].add((s['x'],s['y'],s['mac_x'],s['mac_y']))
  cmd('SET_INPUT 0 8 2');run(4);s=state();ref=expected(s)
  tick=s['ticks'];run(3);assert state()['ticks']==tick
  cmd('SCANLINE_PROFILE ENABLE');run(2)
  for start in range(0,256,16):
   for r in cmd(f'SCANLINE_PROFILE ROWS {start} 16')['rows']:
    if r['valid']:
     assert r['line_cycles']==1820 and not r.get('overrun',0),(opponent,r)
     timing_rows+=1
  for row in range(80,232):
   regs=stop_at('po_body_pixels_done');assert regs[10]==row,(row,regs[10])
   actual=read('SRAM',(regs[28]|regs[29]<<8)-224+16,W)
   desired=ref[row*W:(row+1)*W]
   assert actual==desired,('pixels',s,row,[(x,a,b) for x,(a,b) in enumerate(zip(actual,desired)) if a!=b][:8])
   checks+=1
  if target==170:
   rgb=bytes(c for v in ref for c in ((v&7)*255//7,((v>>3)&7)*255//7,(v>>6)*85))
   preview.append(Image.frombytes('RGB',(W,H),rgb))
  cmd('SET_INPUT 0 8 2');run(4);s=state()
 while s['age']<359:
  run(1);s=state();seen_poses[opponent].add(s['pose']);motion[opponent].add((s['x'],s['y'],s['mac_x'],s['mac_y']))
 assert s['sd_reads']==initial
 old_ticks=s['ticks'];run(1);s=state();assert s['ticks']==old_ticks+1 and s['age']==360,s
 for _ in range(600):
  run(1);s=state()
  if s['loading']:assert var('render_lines_count')==0;loading_checks+=1
  if not s['loading'] and s['enabled'] and s['opponent']==(opponent+1)%14 and s['age']<5:break
 else:raise AssertionError('opponent load timeout')
 assert len(seen_poses[opponent])==p['poses'],(opponent,seen_poses[opponent])
 assert len({v[0] for v in motion[opponent]})>10 and len({v[1] for v in motion[opponent]})>=10
 assert len({v[2] for v in motion[opponent]})>90 and len({v[3] for v in motion[opponent]})>60
 print('Verified',p['name'],'poses',len(seen_poses[opponent]),flush=True)
assert loading_checks>14
preview[0].resize((384,464),Image.Resampling.NEAREST).save(OUT/'verified-scene.png')
report={'profiles':14,'asset_rows':asset_checks,'line_buffer_checks':checks,'timing_rows':timing_rows,'scanline_cycles':1820,'zero_height_loading_samples':loading_checks,'opponent_interval_frames':360,'spi_peak_bytes':max(p['bytes'] for p in profiles),'hardware_tested':False}
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');cmd('EMU_SET frame_limiter 1');print(report)

