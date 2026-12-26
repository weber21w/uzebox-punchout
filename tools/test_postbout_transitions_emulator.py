"""Exercise the whole post-bout fade/music/profile handoff on the AVR emulator."""
from playable_probe import *
import struct,re,argparse,subprocess
from avr_tools import tool
from fade_assets import fade_data
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cartridge',type=Path,default=O/'PUNCHOUT.UZE');parser.add_argument('--elf',type=Path,default=O/'Playable.elf');args=parser.parse_args()
args.cartridge=args.cartridge.resolve();args.elf=args.elf.resolve()
symbols.clear()
for line in subprocess.check_output([tool('avr-nm'),'-n','-S',str(args.elf)],text=True).splitlines():
 parts=line.split()
 if len(parts) in (3,4):symbols[parts[-1]]=int(parts[0],16)&65535
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 2');run(2);cmd('SET_INPUT 0 0 2');run(2)
def ready(scene=None):
 for _ in range(240):
  if not var('po_loading') and var('po_enabled') and (scene is None or var('po_scene')==scene):return
  run(10)
 raise AssertionError(state())
def raster():
 cmd('SCANLINE_PROFILE ENABLE');run(2);rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),[(r['row'],r['line_cycles']) for r in rows if r['line_cycles']!=1820]
 cmd('SCANLINE_PROFILE DISABLE')
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {args.cartridge}')
for _ in range(6):run(200)
press(4);ready();press(8);run(10)
raster()
# Settle on the last victory pose, then observe the actual transition.
for off,v in ((0,5),(2,1),(4,10),(5,1),(6,214),(7,1)):put(rf+off,v)
put(core+0x50,0x41);put(core+0x51,0x81)
seen=[];fade_fields=[];fade_vsync=[];fade_clock=[];audio=[];lut=fade_data();colors=bytes((114,183,23,255));expected=[colors]
for limit in (48,32,16,0):
 colors=bytes(lut[256+(lut[v]-16 if lut[v]>=16 else 15)] if lut[v]>=limit else v for v in colors);expected.append(colors)
for _ in range(1600):
 run(1)
 if var('po_scene')==17 and not var('po_loading') and var('po_enabled'):break
 if not var('po_scene'):
  colors=read(symbols['po_mac_fade'],4)
  if not seen or colors!=seen[-1]:
   seen.append(colors);fade_fields.append(cmd('GET_STATE')['frame']);fade_vsync.append(var('vsync_counter',2));fade_clock.append(var('po_transition_clock'))
   if colors==bytes(4):
    run(2);raster();cmd(f'SCREENSHOT {O/"postbout-fight-black.png"}')
    assert all(read(symbols["po_lines"]+offset,224)==bytes(224) for offset in (0,224)),"cached floor did not fade to black"
  if var('po_phase')==4 and var('po_audio_track')==3:audio.append(var('po_audio_fields',2))
else:raise AssertionError(state())
assert seen==expected,([list(x) for x in seen],[list(x) for x in expected])
vsync_intervals=[(b-a)&65535 for a,b in zip(fade_vsync[1:],fade_vsync[2:])]
# Frame polls observe different foreground execution points. Exact cadence
# is verified at the final palette-call return by test_fade_cadence_emulator.
assert audio and max(audio)>=40
fields=var('po_audio_fields',2);assert 76<=fields<100,fields
assert var('po_audio_track')==0
raster();run(4)
# The controls continue from the same music frame, not the beginning.
fields=var('po_audio_fields',2);controls=read(symbols['po_audio_controls'],14)
track=(O/'audio-6.raw').read_bytes()
assert controls==track[(fields-1)*14:fields*14],(fields,controls.hex(),track[(fields-1)*14:fields*14].hex())
run(70);press(8);ready(40);raster()
assert read(symbols['po_audio_controls'],14)==bytes(14),'profile music was restarted'
before=var('po_sd_reads',2);press(8)
for _ in range(13):
 run(4);assert var('po_scene')==40 and var('po_sd_reads',2)==before
raster();assert var('po_scene_offset',2)==19200
cmd(f'SCREENSHOT {O/"postbout-round-card.png"}')
run(40);assert var('po_scene')==40 and var('po_sd_reads',2)==before
for _ in range(180):
 run(2)
 if var('po_scene')==83 and var('po_enabled') and not var('po_loading'):break
else:raise AssertionError(state())
report=dict(passed=True,fade_colors=[list(x) for x in seen],polled_frames=fade_fields,polled_vsync=fade_vsync,polled_clock=fade_clock,polled_vsync_intervals=vsync_intervals,polled_frame_intervals=[b-a for a,b in zip(fade_fields[1:],fade_fields[2:])],music_continues_at_field=fields,profile_silent=True,scroll_without_sd=True,next_scene=83,scanline_cycles=1820)
(O/'postbout-transitions-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
