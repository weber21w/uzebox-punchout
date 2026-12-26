"""Replay the opening TAS and lock down the verified combo/recovery interval.

Seeds RNG once at entry. Never adjusts timing or patches state during replay.
"""
from pathlib import Path
import json, subprocess, sys
R=Path(__file__).resolve().parents[1]
subprocess.run([sys.executable,'-B',str(R/'tools/compare_tas_first_bout.py'),'--entry-ready','--ticks','2040'],check=True,stdout=subprocess.DEVNULL)
O=R/'build/tas-bk2-entry-comparison'
d=json.loads((O/'comparison.json').read_text());c=d['comparisons']['rng_aligned']
assert c['ticks_compared']==2040
for field in ('mac_hp','opponent_hp','hearts','stars','clock','rng_input_state'):
 assert field in c['matched_fields'],(field,c['first_differences'].get(field))
for field in ('mac_script','opponent_state','opponent_pose'):
 assert c['first_differences'].get(field,{'fight_tick':2041})['fight_tick']>=2041,(field,c['first_differences'].get(field))
n=(R/'build/fidelity-reference/tas-bk2/ram.bin').read_bytes();p=(O/'rng_aligned-ram.bin').read_bytes()
start=d['alignment']['nes_first_fight_trace_row'];hits=[]
for tick in range(1,2041):
 a=n[(start+tick)*2048:(start+tick+1)*2048];b=p[(tick-1)*2048:tick*2048]
 # Recovery completion and both-fighter release, not just visible action codes.
 assert all(a[x]==b[x] for x in (0x50,0x51,0x90)),tick
 assert (a[0x91]==0x83)==(b[0x91]==0x83),tick
 if tick>1 and b[0x398]<p[(tick-2)*2048+0x398]:hits.append(tick)
assert hits==[12,55,96,133,170,207,248,285,322,363,400,437,478,515,552,593,630,667,705,746,898],hits
assert p[818*2048+0x50]==1 # Native rejects the one-poll D-pad tap.
# Native star award: wait for a new script origin, animate, then credit next update.
for tick in range(746,858):
 a=n[(start+tick)*2048:(start+tick+1)*2048];b=p[(tick-1)*2048:tick*2048]
 assert all(a[x]==b[x] for x in (0x341,0x342,0x343,0x344)),('star handshake',tick)
assert p[774*2048+0x50]==12 and p[775*2048+0x50]==0x81
assert p[775*2048+0x342]==0 and p[776*2048+0x342]==1
report=dict(passed=True,script_handshake_ticks=2040,combat_values_ticks=2040,hit_ticks=hits,limitations='RNG seeded once at entry; mutable RNG output still differs; host core, not cycle-exact AVR TAS replay.')
(O/'combo-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))


