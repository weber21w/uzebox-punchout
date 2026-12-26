from playable_probe import *
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
def press(mask,n=4):cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 1');run(2)
press(4);run(60);press(8);run(4)
base=symbols['core']
cmd(f'WRITE_MEM SRAM {(base+0x142)&4095} 1')
reads=var('po_sd_reads',2);press(8,1)
poses=set();cmd('SCANLINE_PROFILE ENABLE')
for _ in range(82):
 run(1);pose=var('po_mac');poses.add(pose)
 if pose in (85,91,92):cmd(f'SCREENSHOT {O/f"uppercut-{pose}.png"}')
 assert not var('po_error')
rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
# The display can skip one-field transitions during catch-up. Every stored
# pose is separately pixel/cycle checked by test_playable_mac.py.
assert {85,86,90,91,92,94,82}<=poses,poses
assert var('po_sd_reads',2)==reads
cmd('SCANLINE_PROFILE DISABLE')
report=dict(passed=True,uppercut_pose_ids=sorted(poses),scanline_cycles=1820,no_sd_reads=True)
(O/'combat-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
