from playable_probe import *
import subprocess
avr=Path.home()/'AppData/Local/Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin/avr-gcc.exe'
(O/'scene-offsets.c').write_text('#include <stddef.h>\n#include "PunchOutCore.h"\nconst unsigned offsets[]={offsetof(PunchOutCore,round_flow)};\n')
subprocess.run([str(avr),'-mmcu=atmega644','-Os','-DPO_DIAGNOSTICS=0','-DVIDEO_MODE=1','-DPO_PACKED_BYTES=816','-I'+str(O),'-I'+str(O.parents[3]/'kernel'),'-S',str(O/'scene-offsets.c'),'-o',str(O/'scene-offsets.s')],check=True)
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
rf=core+int(re.search(r'\.word\s+(\d+)',(O/'scene-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 3');run(3)
def loaded():
 for _ in range(100):
  if var('po_enabled') and not var('po_loading') and var('po_scene')<82:return
  run(30)
 raise AssertionError(state())
def record():
 scene=var('po_scene');raw=(O/f'SC{scene-14}.DAT').read_bytes();y=raw[13]
 if not y:return
 values=[var('po_wins'),var('po_losses'),var('po_kos')]
 for i in range(6):
  digit=(values[i//2]//(1 if i%2 else 10))%10
  for row in range(8):
   address=1280+(y+row)*80+raw[14]+(i//2)*9+(i%2)*3
   actual=bytes(cmd(f'READ_MEM SPIRAM {address} 3')['values'])
   expected=raw[16+digit*24+row*3:19+digit*24+row*3]
   assert actual==expected,(scene,values,i,row)

def raster(scene):
 loaded();assert var('po_scene')==scene,(scene,state(),var('po_scene'));record()
 cmd('SCANLINE_PROFILE ENABLE');run(4)
 rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),[(r['row'],r['line_cycles']) for r in rows if r['line_cycles']!=1820]
 cmd('SCANLINE_PROFILE DISABLE');cmd(f'SCREENSHOT {O/f"scene-{scene}-emulator.png"}')
 print('screen',scene,'timing passed',flush=True)
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
raster(14);press(8);loaded();raster(39);press(8);loaded();assert var('po_page')==1;run(4)
# Non-default bout state catches an accidental PO_StartMatch on resume.
for address,value in ((0x391,63),(0x392,63),(0x393,63),(0x398,41),(0x399,41),(0x39a,41),(0x321,1),(0x322,7),(0x323,1),(0x324,7),(0x342,2),(0x34a,66)):
 put(core+address-0x200,value)
def expire_clock():
 for address in (0x302,0x304,0x305,0x306,0x307):put(core+address-0x200,0)
 run(12);loaded()
for round_number in (1,2):
 expire_clock();raster(53 if round_number==1 else 67)
 snapshot=read(core,816);run(90);assert read(core,816)==snapshot,'fight changed during corner'
 hearts=read(core+0x123,2);health=(var('po_health'),var('po_opp_health'))
 cmd('SET_INPUT 0 8 600');run(4);loaded();run(8)
 cmd('SET_INPUT 0 0 2');run(2)
 assert var('po_scene')==0 and var('po_page')==1 and read(rf+3,1)[0]==round_number+1,state()
 assert read(core+0x123,2)==bytes((2,0)) and (var('po_health'),var('po_opp_health'))==health==(63,41),'corner reset health'
 assert read(core+0x142,1)==bytes((2,)),'corner reset stars'
expire_clock();assert var('po_scene')==18,'round three must go to decision'
press(8);loaded();press(8);loaded()
put(rf,4);put(rf+2,1);run(4);loaded();raster(17);assert var('po_audio_track')==0
press(8);loaded();assert var('po_scene')==40;record();press(8);loaded();assert var('po_opponent')==1 and var('po_page')==1
put(rf,4);put(rf+2,2);run(4);loaded();raster(18);assert var('po_audio_track')==0
press(8);loaded();assert var('po_scene')==40;record();press(8);loaded();assert var('po_opponent')==1 and var('po_page')==1
put(rf,4);put(rf+2,2);run(4);loaded();press(4);loaded();assert var('po_scene')==14
# Follow all championship/ending branches using natural screen confirmations.
def launch(match):
 if var('po_scene')!=14:press(4);loaded()
 for _ in range((match-var('po_opponent'))%14):press(128)
 press(8);loaded();assert var('po_scene')==39+match
 press(8);loaded();assert var('po_page')==1

def win():
 put(rf,4);put(rf+2,1);run(4);loaded();assert var('po_scene')==17

for match,path in ((2,[19,22,42]),(6,[20,23,46]),(12,[21,24,25,52]),(13,list(range(27,39))+[14])):
 launch(match);win()
 previous_fields=0
 for scene in path:
  press(8);loaded();assert var('po_scene')==scene,(match,scene,state(),var('po_scene'))
  if 28<=scene<=38:
   assert var('po_audio_fields',2)>previous_fields,'ending music restarted'
  previous_fields=var('po_audio_fields',2)
# Three losses lead to game over and then the title.
launch(0)
for loss in range(3):
 put(rf,4);put(rf+2,2);run(4);loaded();assert var('po_scene')==18
 press(8);loaded()
 if loss<2:assert var('po_scene')==39;press(8);loaded()
 else:assert var('po_scene')==26
press(8);loaded();assert var('po_scene')==14
# Exercise every resource and its raster, using only successor injection.
for scene in range(14,82):
 put(symbols['po_next'],scene);press(8);loaded();raster(scene)
heap=symbols['__heap_start'];gap=bytearray()
for a in range(heap,0x1100,128):gap+=read(a,min(128,0x1100-a))
untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap));assert untouched>=128,untouched
report=dict(passed=True,screens=68,scanline_cycles=1820,corner_preserves_state=True,championship_routes=True,ending_returns_to_title=True,ending_music_continuous=True,live_record_digits=True,three_loss_gameover=True,minimum_stack_gap=untouched)
(O/'scene-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
cmd('PAUSE');cmd('EMU_SET frame_limiter 1')

