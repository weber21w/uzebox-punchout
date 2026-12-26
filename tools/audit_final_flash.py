"""Reproducible flash/resource audit; does not change the playable cartridge."""
from pathlib import Path
import json,subprocess,math,sys,hashlib
from mini6502 import CPU
R=Path(__file__).resolve().parents[1];O=R/'default/playable/final-budget';O.mkdir(exist_ok=True)
Z=R.parent/'Zelda3';K=R.parents[1]/'kernel'
AVR=Path.home()/'AppData/Local/Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin'
prg=(R/'assets/punchout.nes').read_bytes()[16:131088]
class Memory(list):
 def __init__(self):
  super().__init__([0]*65536);self[0x8000:0xa000]=prg[8*8192:9*8192];self[0xa000:]=prg[13*8192:];self.writes=[]
 def __setitem__(self,a,v):
  super().__setitem__(a,v)
  if isinstance(a,int) and 0x4000<=a<=0x4017:self.writes.append((a,v))
periods=[428,380,340,320,286,254,226,214,190,160,142,128,106,85,72,54]
samples=[]
for request in range(1,8):
 m=Memory();m[0xf3]=request;CPU(m).call(0x8025)
 regs=dict(m.writes);addr=0xc000+regs[0x4012]*64;n=regs[0x4013]*16+1
 assert addr+n<=65536
 seconds=n*8*periods[regs[0x4010]&15]/1789773
 samples.append(dict(request=request,address=hex(addr),source_bytes=n,rate=regs[0x4010]&15,hardware_loop=bool(regs[0x4010]&64),one_pass_seconds=round(seconds,6),estimated_delta4_bytes=math.ceil((int(seconds*15205)+1)/2),label='unidentified; needs game-event trace'))
# Observe chained starts with the original driver's frame timers. Request 1
# hardware-loops until stopped; its duration is controlled by the game event.
chains=[]
for request in range(1,8):
 m=Memory();m[0xf3]=request;cpu=CPU(m);starts=[]
 for frame in range(130):
  m.writes=[];cpu.call(0x8025)
  if (0x4015,31) in m.writes:starts.append(dict(frame=frame,request=m[0xf7]))
  m[0xf3]=0
 chains.append(dict(request=request,starts=starts,active_request_after_130_frames=m[0xf7]))
# Assemble only the ordinary-HSYNC mixer in each implementation. Zelda's
# visible hook is renderer-specific and is intentionally NOT counted as a
# drop-in replacement for Punch-Out's visible hook.
mixers={}
for name,path in [('four_voice',R/'src/2a03_inline.s'),('zelda_five_voice',Z/'audio/apu_inline.s')]:
 source=path.read_text()
 if name=='zelda_five_voice':source=source[:source.rfind('#ifndef MODE3',0,source.index('.global update_sound_spi'))]
 file=O/(name+'.s');file.write_text(source)
 subprocess.run([str(AVR/'avr-gcc.exe'),'-mmcu=atmega644','-DF_CPU=28636360UL','-DAUDIO_OUT_VSYNC_CYCLES=66','-DAUDIO_OUT_HSYNC_CYCLES='+str(175 if name=='four_voice' else 217),'-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-I'+str(R/'default/playable'),'-I'+str(K),'-x','assembler-with-cpp','-c',str(file),'-o',str(file.with_suffix('.o'))],check=True)
 output=subprocess.check_output([str(AVR/'avr-size.exe'),'-A',str(file.with_suffix('.o'))],text=True)
 sections={l.split()[0]:int(l.split()[1]) for l in output.splitlines() if l.startswith('.')}
 mixers[name]=dict(text_bytes=sections.get('.text',0),local_bss_bytes=sections.get('.bss',0))
report=dict(current=json.loads((R/'default/playable/budget.json').read_text()),samples=samples,request_chains=chains,normal_mixer_objects=mixers,normal_mixer_delta=mixers['zelda_five_voice']['text_bytes']-mixers['four_voice']['text_bytes'],sample_estimate_note='Size only: one-pass duration resampled to 15205 Hz, 4-bit delta plus terminator. No DAC-state, gain, quality or nibble-range validation; request names/event lifetimes unverified.',remaining_unmeasured=['Punch-Out visible sample hook and timing compensation','sample start/stop/priority and interrupted playback controls','phase-specific partial resource loader and pose retention','remaining cinematic animation, dialogue and attract player (bout entrances are linked)','remaining SFX channel arbitration','upper-screen renderer and remaining fighter animations'],final_flash_bytes=None)
report['estimated_all_delta4_bytes']=sum(s['estimated_delta4_bytes'] for s in samples)+7*3
if '--music' in sys.argv:
 from extract_playable_audio import extract,encode
 tracks=[];unique={}
 for request in range(1,32):
  if request in (27,28):continue # Explicit stop commands in the original driver.
  try:
   states,loop=extract(request);stream=bytes(encode(states,loop))
   decoded=[];state=bytearray(14);at=0
   while stream[at]:
    duration=stream[at];mask=int.from_bytes(stream[at+1:at+3],'little');at+=3
    for channel in range(14):
     if mask&(1<<channel):state[channel]=stream[at];at+=1
    decoded.extend([bytes(state)]*duration)
   assert decoded==states, ('music round trip',request)
   assert stream[at:]==bytes((0,1 if loop is not None else 0,0))
   unique.setdefault(stream,request)
   (O/f'music-{request:02}.bin').write_bytes(stream)
   item=dict(request=request,frames=len(states),bytes=len(stream),loop=loop,duplicate_of=unique[stream] if unique[stream]!=request else None)
  except Exception as error:item=dict(request=request,error=str(error))
  tracks.append(item);print(item,flush=True)
 report['music_request_inventory']=tracks
 report['music_unique_stream_bytes']=sum(map(len,unique))
 report['music_unique_stream_count']=len(unique)
 report['music_inventory_passed']=not any('error' in row for row in tracks)
 report['music_note']='Requests 1..31 excluding explicit stops 27/28; driver-output inventory, not verified game-event labels. Uses existing four-voice export model.'
report['presentation_resources']=json.loads((R/'default/playable/scenes.json').read_text())
report['ring_hud']=json.loads((R/'default/playable/ring-report.json').read_text())
report['bout_entrances']=json.loads((R/'default/playable/entrances.json').read_text())
report['cartridge_sha256']=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest()
report['storage_backend']='Resident bootloader 5.0.06+ by default; --legacy-sd restores kernel fallback'
for key,file in [('resident_knockdown_validation','resident-knockdown-validation.json'),('round_recovery_validation','round-recovery-validation.json'),('punch_animation_validation','punch-animation-validation.json'),('punch_emulator_validation','punch-emulator-validation.json'),('flamenco_palette_validation','flamenco-palette-validation.json'),('mac_pixel_validation','mac-animation-validation.json'),('knockdown_exhaustion_validation','knockdown-assets-validation.json'),('knockdown_overlays','knockdown-assets.json'),('profile_animation','profile-animation-validation.json'),('scene_validation','scene-emulator-validation.json'),('entrance_validation','entrance-emulator-validation.json')]:
 path=R/'default/playable'/file
 if path.exists():report[key]=json.loads(path.read_text())
(O/'audit.json').write_text(json.dumps(report,indent=2));print('AUDIT',O/'audit.json',flush=True)
if '--music' in sys.argv:assert report['music_inventory_passed'], 'Incomplete music inventory; see audit errors'
