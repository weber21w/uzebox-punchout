"""Exercise all original entrance resources, music, timing and fight handoff."""
from playable_probe import *
from capture_bout_intros import capture
import sys,struct
from resident_lz import unpack
from test_playable_count_assets import length

def visible_pixels(pixels):
 if var('render_lines_count')==192:
  from compact_hud import crop_rgb
  return crop_rgb(pixels)
 if var('render_lines_count')==200:return pixels[20*240:44*240]+pixels[48*240:224*240]
 return pixels

def put(name,value):cmd(f'WRITE_MEM SRAM {symbols[name]&4095} {value}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 1');run(3)
def loaded():
 for _ in range(60):
  if var('po_enabled') and not var('po_loading'):return
  run(30)
 raise AssertionError(state())
def region(kind,a,n):return b''.join(bytes(cmd(f'READ_MEM {kind} {k} {min(256,a+n-k)}')['values']) for k in range(a,a+n,256))
try:
 cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
 reports=[]
 for match in map(int,sys.argv[1:]) if len(sys.argv)>1 else range(14):
  if var('po_scene')!=14:
   # Leave active simulation before changing the opponent fixture. A paused
   # CPU may otherwise still be inside a table read for the previous boxer.
   press(4);assert var('po_pause')==1,state()
   press(128);assert var('po_pause')==2,state()
   press(8);loaded();assert var('po_scene')==14,state()
  put('po_opponent',match);put('po_next',82+match);press(8);loaded()
  assert var('po_scene')==82+match and not var('po_error'),state()
  banks=var('po_spi_banks');scene_base=var('po_scene_bank')*65536
  assert scene_base==(131072 if banks>=4 else 0),(match,banks,scene_base)
  assert bool(var('po_fast_ready'))==(banks>=4)
  reads=var('po_sd_reads',2);ticks=var('po_ticks',2);data=capture(match);first=data['frames'][0][0];checks=0;lag=0;pixel_check=0;handoff_first=None
  if 'po_intro_patch_done' in symbols:
   # Inspect committed patches even when playback is behind the audio clock.
   # Frame polling can miss every short completed-patch window in a busy movie.
   for threshold in (60,(data['duration']-first)//2):
    while True:
     cmd(f'RUN_TO {symbols["po_intro_patch_done"]//2}')
     deadline=time.monotonic()+45
     while time.monotonic()<deadline:
      if cmd('GET_STATE')['paused']:break
      time.sleep(.005)
     else:raise RuntimeError(('Intro patch completion not reached',match,threshold))
     due=var('po_anim_due',2)
     if due>threshold:
      rgb=region('SRAM',var('po_scene_palette')*256&4095,768);ids=region('SPIRAM',scene_base+1280,var('render_lines_count')*80)
      pixels=bytes(rgb[c*256+v] for v in ids for c in range(3))
      original=next(raw for time,raw in reversed(data['frames'][:-1]) if time-first<due)
      assert pixels==visible_pixels(original),(match,due,'committed frame mismatch')
      assert var('po_sd_reads',2)==reads and var('po_ticks',2)==ticks
      pixel_check+=1
     cmd('STEP_INTO')
     if due>threshold:break
  cmd('SCANLINE_PROFILE ENABLE');run(3)
  rows=[]
  start=var('first_render_line')-1;end=start+var('render_lines_count')
  for y in range(start,end,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,end-y)}')['rows']
  assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),match
  cmd('SCANLINE_PROFILE DISABLE')
  for step in range(2000):
   if var('po_scene')<82:break
   assert not var('po_error'),state()
   assert var('po_sd_reads',2)==reads,(match,'SD access during intro')
   assert var('po_ticks',2)==ticks,'fight advanced during introduction'
   for attempt in range(8):
    if not var('busy'):break
    run(1)
   fields=var('po_audio_fields',2);expected=data['audio'][first+fields-1] if 0<first+fields<=len(data['audio']) else bytes(14)
   assert read(symbols['po_audio_controls'],14)==expected,(match,fields,'intro audio')
   checks+=1;age=var('po_age',2);due=var('po_anim_due',2);
   if var('po_window',2):lag=max(lag,age-due)
   elif handoff_first is None:handoff_first=cmd('GET_STATE')['frame']
   if pixel_check<2 and due>age and age>(60 if not pixel_check else (data['duration']-first)//2):
    rgb=region('SRAM',var('po_scene_palette')*256&4095,768);ids=region('SPIRAM',scene_base+1280,var('render_lines_count')*80)
    pixels=bytes(rgb[c*256+v] for v in ids for c in range(3))
    original=next(raw for time,raw in reversed(data['frames'][:-1]) if time-first<due)
    assert pixels==visible_pixels(original),(match,age,due,'frame mismatch')
    pixel_check+=1
   run(1 if pixel_check==1 and age>(data['duration']-first)//2-30 and var('po_window',2) else 30)
  else:raise AssertionError((match,'intro did not finish',state(),var('po_age',2),var('po_anim_due',2)))
  loaded();assert var('po_scene')==0 and var('po_page')==1 and var('po_opponent')==match,state()
  assert var('po_sd_reads',2)==reads,(match,'SD access at handoff')
  # The original clock already ran during the end of the entrance.
  native=data['handoff_ram'];ticks_now=var('po_ticks',2)
  clock=read(symbols['core']+0x302-512,6)
  actual=(180-(clock[0]*60+clock[2]*10+clock[3]))*25600+(clock[4]<<8)+clock[5]
  initial=(native[0x302]*60+native[0x304]*10+native[0x305])*25600+(native[0x306]<<8)+native[0x307]
  rate=(native[0x308]<<8)|native[0x309]
  assert abs(actual-(initial+ticks_now*rate))<=rate,(match,'entry clock phase',actual,initial,ticks_now,rate)

  assert pixel_check,(match,'animation never caught up')
  fight=(O/f'PF{match:02}.DAT').read_bytes();common_at=struct.unpack_from('<I',fight,44)[0]-32768
  observed=region('SPIRAM',32768,len(fight))
  assert observed[:common_at]==fight[:common_at] and observed[common_at+7168:]==fight[common_at+7168:],(match,'resident fight expansion')
  common_at=struct.unpack_from('<I',fight,44)[0]-32768;size=fight[20]*256
  common=unpack(fight[common_at:common_at+length(fight[common_at:],size)],size)
  assert region('SPIRAM',0,size)==common,(match,'common data expansion')
  if 'po_crowd_front' in symbols:
   # This page intentionally holds crowd colors during the upper raster.
   # Observe it only after the fixed top/body palette handoff has completed.
   cmd(f'RUN_TO {symbols["po_body_pixels_done"]//2}')
   deadline=time.monotonic()+45
   while time.monotonic()<deadline:
    if cmd('GET_STATE')['paused']:break
    time.sleep(.01)
   else:raise RuntimeError('Body palette handoff was not reached')
  body=read(symbols['po_palette'],256)
  codes=[hi*16+lo for hi in range(6) for lo in range(6)] if 'po_crowd_front' in symbols else range(256)
  assert all(body[i]==fight[48+(i>>4)] for i in codes),(match,'fight palette not restored')
  run(60)
  expected=(O/f'ring-spi-{match:02}.bin').read_bytes()
  lines=var('render_lines_count');compact=lines in (192,200)
  if lines==192:
   from compact_hud import crop_ring
   expected=crop_ring(expected,json.loads((O/'ring-spi-report.json').read_text())['lookup'])
  elif compact:expected=expected[20*80:44*80]+expected[24*80:]
  if 'po_crowd_front' in symbols:expected=bytes(v+64 for v in expected[:6400])+expected[6400:]
  ring=region('SPIRAM',32768+common_at,7168)
  assert all(ring[y*80:y*80+80]==expected[y*80:y*80+80] for y in range(80) if not (4<=y<(12 if lines==192 else 20) if compact else 24<=y<40)),(match,'static ring corrupted after handoff')
  assert ring[6400:]==expected[6400:],(match,'HUD glyphs overwritten')
  cmd(f'SCREENSHOT {O/f"intro-handoff-{match:02}.png"}')

  reports.append(dict(match=match,spi_banks=banks,preloaded=banks>=4,playback_and_handoff_sd_reads=0,audio_checkpoints=checks,pixels_verified=True,pixel_checkpoints=pixel_check,entry_clock_verified=True,fight_bytes_verified=True,common_bytes_verified=True,ring_palette_restored=True,ring_map_verified_after_60_fields=True,max_patch_lateness=lag,duration=data['duration']-first,handoff_fields_upper_bound=0 if handoff_first is None else cmd('GET_STATE')['frame']-handoff_first-30))
  print(reports[-1],flush=True)
 heap=symbols['__heap_start'];gap=b''.join(read(a,min(128,0x1100-a)) for a in range(heap,0x1100,128));untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap));assert untouched>=80,untouched
 (O/('entrance-emulator-validation.json' if banks<4 else f'entrance-{banks*64}-emulator-validation.json')).write_text(json.dumps(dict(passed=True,entrances=reports,scanline_cycles=1820,minimum_stack_gap=untouched),indent=2));print('PASS ENTRANCES',untouched,flush=True)
finally:cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
