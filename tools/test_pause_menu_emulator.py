"""Cartridge pause menu: freeze, restore HUD, suppress confirm punch, exit title."""
from playable_probe import *
core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
def press(mask,n=4):cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 2');run(2)
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200);press(4)
for _ in range(180):
 if var('po_enabled') and not var('po_loading') and not var('po_scene'):break
 run(20)
else:raise AssertionError(state())
run(10);press(4);assert var('po_pause')==1
frozen=read(core,816);ticks=var('po_ticks',2);audio=var('po_audio_fields',2);sd=var('po_sd_reads',2)
run(180)
assert read(core,816)==frozen and var('po_ticks',2)==ticks
assert var('po_audio_fields',2)==audio and var('po_sd_reads',2)==sd
assert read(symbols['po_audio_controls'],14)==bytes(14)
cmd(f'SCREENSHOT {O/"pause-back.png"}')
press(128);assert var('po_pause')==2
cmd(f'SCREENSHOT {O/"pause-title.png"}')
assert read(core,816)==frozen and var('po_ticks',2)==ticks
press(4);assert var('po_pause')==0 and not var('po_scene')
assert (var('po_ticks',2)-ticks)&65535<12
# Logical A is the second of the eight serial bits (physical SNES Y).
# It resumes BACK; its confirmation must not throw a punch.
press(4);assert var('po_pause')==1
press(2);assert var('po_pause')==0
assert var('po_action')==0,state()
run(8);assert var('po_ticks',2)>ticks
cmd(f'SCREENSHOT {O/"pause-resumed.png"}')
cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
first=var('first_render_line')-1;end=first+var('render_lines_count')
for y in range(first,end,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,end-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE')
press(4);press(128);assert var('po_pause')==2
press(8)
for _ in range(240):
 if var('po_scene')==14 and not var('po_loading') and var('po_enabled'):break
 run(10)
else:raise AssertionError(state())
assert not var('po_pause')
import hashlib
report=dict(passed=True,paused_video_frames=180,core_frozen=True,audio_frozen=True,no_pause_sd_reads=True,resume_no_catchup=True,confirm_not_punch=True,title=True,scanline_cycles=1820,
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'pause-menu-validation.json').write_text(json.dumps(report,indent=2));print(report)
