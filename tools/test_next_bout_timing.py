"""Kaiser entry and first duck/counterpunch, native BK2 completed-update reference."""
from pathlib import Path
import json,subprocess,sys
from capture_bout_intros import capture
R=Path(__file__).resolve().parents[1];O=R/'build/tas-next-bout-comparison'
if '--reuse' not in sys.argv:subprocess.run([sys.executable,'-B',str(R/'tools/compare_tas_next_bout.py'),'--entry-ready','--ticks','1400'],check=True,stdout=subprocess.DEVNULL)
d=json.loads((O/'comparison.json').read_text());start=d['alignment']['nes_entry_trace_row']
n=(R/'build/fidelity-reference/tas-next-bout/ram.bin').read_bytes();p=(O/'rng_aligned-ram.bin').read_bytes()
rows=[n[i:i+2048] for i in range(0,len(n),2048)]
entry=capture(1);clock=start-entry['entry_tail'];checks=0
for t,x,y,opp,mac in entry['positions']:
 if t<entry['clock_start']:continue
 r=rows[clock+t-entry['clock_start']]
 assert (x,y,opp,mac)==tuple(r[a] for a in (0xb0,0xb1,0xa1,0x61)),t
 checks+=1
assert entry['handoff_ram'][0x304:0x308]==rows[start][0x304:0x308]
fields=(0x391,0x398,0x323,0x324,0x342,0x50,0x90,0xa1,0x306,0x307)
for tick in range(1,1068):
 a=rows[start+tick];b=p[(tick-1)*2048:tick*2048]
 assert all(a[x]==b[x] for x in fields),(tick,[(hex(x),a[x],b[x]) for x in fields if a[x]!=b[x]])
 assert a[0x302]*60+a[0x304]*10+a[0x305]==180-(b[0x302]*60+b[0x304]*10+b[0x305]),tick
for tick in range(308,333):assert p[(tick-1)*2048+0x50]==14,tick
assert p[332*2048+0x50]==129
assert p[344*2048+0x398]==58
assert p[358*2048+0x50]==129
assert p[360*2048+0x50]==13
# Kaiser waits for Mac's uppercut at $908D: branch at 362, pose at 363.
for tick in range(345,405):
 a=rows[start+tick];b=p[(tick-1)*2048:tick*2048]
 assert all(a[x]==b[x] for x in (0x92,0x93,0x94,0x95,0xa1)),('hurt stream',tick)
assert p[360*2048+0x93]==6 and p[361*2048+0x93]==12
assert p[361*2048+0xa1]==34 and p[362*2048+0xa1]==0
# Referee releases $BB after the opponent stream; rise begins next update.
for tick in range(404,860):
 a=rows[start+tick];b=p[(tick-1)*2048:tick*2048]
 assert all(a[x]==b[x] for x in (0x92,0x93,0x94,0x95,0xa1,0xb0,0xb1,0xbb)),('fall/get-up stream',tick)
assert p[646*2048+0xbb]==1 and p[647*2048+0xbb]==3
assert p[647*2048+0xa1]==0x34 and p[648*2048+0xa1]==0x36
# The final move-to-target pose keeps its four-update duration.
assert all(p[(t-1)*2048+0xa1]==0xc4 for t in range(846,850))
assert p[849*2048+0xa1]==8
# Restore health while the count/animation lock remains active.
assert p[858*2048+0x398]==0 and p[859*2048+0x398]==48
# Native $9D49 releases the walk-in handshake at 879, pose $80 at 882.
assert p[877*2048+0xbb]==0 and p[878*2048+0xbb]==1
assert p[880*2048+0xbb]==0 and p[881*2048+0xa1]==0x80
for tick in range(860,1068):
 a=rows[start+tick];b=p[(tick-1)*2048:tick*2048]
 assert all(a[x]==b[x] for x in (0x92,0x93,0x94,0x95,0xa1,0xb0,0xb1,0xbb)),('return stream',tick)
for tick in range(860,882):
 assert p[(tick-1)*2048+5]==1 and p[(tick-1)*2048+0x300]==0,tick
for tick in range(1,1088):
 assert p[(tick-1)*2048+0x398]==rows[start+tick][0x398],('health',tick)
# One opponent dispatch per update: retain the final pose on get-up handoff.
assert p[947*2048+0xa1]==0x82 and p[947*2048+0x90:947*2048+0x92]==bytes((0x81,0))
assert p[948*2048+0xa1]==0xc0 and p[948*2048+0x92]==6
# $B12B selects post-knockdown set 1, whose Kaiser pointer is $93C1.
assert p[948*2048+0x35]==1
assert p[948*2048+0x3b:948*2048+0x3d]==bytes((0xc1,0x93))
assert p[949*2048+0x90]==1 and p[949*2048+0xa1]==0xc0
assert p[965*2048+0x398]==46
# Native Mac return clears $05 at 924, enables time at 925, ticks at 926.
for tick in range(879,1089):
 a=rows[start+tick];b=p[(tick-1)*2048:tick*2048]
 # The next knockdown differs at 1088; clock first differs a tick later.
 if tick<1088:assert a[5]==b[5],('fall latch',tick)
 assert a[0x306:0x308]==b[0x306:0x308],('clock fraction',tick)
 assert a[0x302]*60+a[0x304]*10+a[0x305]==180-(b[0x302]*60+b[0x304]*10+b[0x305]),('clock',tick)
assert p[923*2048+5]==0 and p[924*2048+0x300]==1
assert p[924*2048+0x306:924*2048+0x308]==p[923*2048+0x306:923*2048+0x308]
assert p[925*2048+0x306:925*2048+0x308]!=p[924*2048+0x306:924*2048+0x308]
# The 1010 random star holds both completed punch scripts until 1043.
for tick in range(966,1045):
 a=rows[start+tick];b=p[(tick-1)*2048:tick*2048]
 assert all(a[x]==b[x] for x in (0x341,0x342,0x343,0x344,0x347)),('post-KD star',tick)
assert p[1009*2048+0x343]==128
assert p[1033*2048+0x50]==10 and p[1033*2048+0x343]==9
assert p[1043*2048+0x342]==2
# Starting the uppercut does not request an immediate opponent dodge.
assert p[1044*2048+0x50]==13
assert p[1044*2048+0x90]==1 and p[1046*2048+0xa1]==0xc0
report=dict(passed=True,match=1,matched_updates=1067,native_entry_tail=entry['entry_tail'],entry_pose_checks=checks,duck_updates=[308,332],counterpunch_tick=345,counterpunch_damage=3,uppercut_start_tick=361,hurt_branch_tick=362,hurt_pose_exit_tick=363,getup_signal_tick=648,getup_pose_tick=649,getup_health_tick=860,walk_in_signal_tick=879,walk_in_pose_tick=882,opponent_stream_matched_through=1067,getup_idle_request_tick=948,getup_idle_pose_tick=949,clock_resume_tick=926,clock_matched_through=1088,health_matched_updates=1087,next_differences=d['comparisons']['rng_aligned']['first_differences'],limitations='Host core, RNG and crowd phase seeded once at Kaiser entry; no per-update correction. NES PPU crowd-upload stalls and menu/intro RNG continuity are not modeled; later uppercut still differs.')
(O/'next-bout-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
