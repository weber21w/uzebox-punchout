"""Check original entry completion, tail poses, and packaged clock handoff."""
from pathlib import Path
import json
from capture_bout_intros import capture,O
R=Path(__file__).resolve().parents[1]
reports=[]
for match in range(14):
 d=capture(match);r=d['handoff_ram'];raw=(O.parent/f'SC{68+match}.DAT').read_bytes()
 assert d['entry_version']==2 and 0<d['entry_tail']<120,(match,d['entry_tail'])
 assert [r[a] for a in (0x50,0x51,0x90,0x91)]==[0x81,0x80,0x81,0],match
 seconds=180-(r[0x302]*60+r[0x304]*10+r[0x305])
 assert raw[272:277]==bytes((seconds//60,seconds%60,r[0x306],r[0x307],2)),match
 reports.append(dict(match=match,entry_tail=d['entry_tail'],clock_elapsed_seconds=180-seconds,clock_fraction=(r[0x306]<<8)|r[0x307]))
# Compare Joe's captured tail against the independently recorded native TAS.
b=(R/'build/fidelity-reference/tas-bk2/ram.bin').read_bytes();rows=[b[i:i+2048] for i in range(0,len(b),2048)]
start=next(i for i,r in enumerate(rows) if r[0x300]==1);d=capture(0);checks=0
for t,x,y,opp,mac in d['positions']:
 if t<d['clock_start']:continue
 r=rows[start+t-d['clock_start']]
 assert (x,y,opp,mac)==tuple(r[a] for a in (0xb0,0xb1,0xa1,0x61)),(t,x,y,opp,mac)
 checks+=1
assert checks>=6,checks
r=rows[start+d['entry_tail']]
assert d['handoff_ram'][0x304:0x308]==r[0x304:0x308]
# The actual port replay must initialize idle, then deliver the TAS's head punch
# with the same first contact, damage, and heart count as the native game.
comparison=json.loads((R/'build/tas-bk2-entry-comparison/comparison.json').read_text())
assert comparison['alignment']['entry_tail_ticks']==d['entry_tail']
out=(R/'build/tas-bk2-entry-comparison/rng_aligned-ram.bin').read_bytes()
ready=start+d['entry_tail']
for tick in range(54):
 a=out[tick*2048:(tick+1)*2048];n=rows[ready+tick+1]
 assert all(a[x]==n[x] for x in (0x391,0x398,0x323,0x324)),tick+1
 if tick<23:assert a[0x50]==n[0x50],tick+1
 if tick<43:assert a[0x90]==n[0x90],tick+1
 if tick<46:assert a[0xa1]==n[0xa1],tick+1
assert out[11*2048+0x398]==91 # first hit lands at native tick 12
report=dict(passed=True,entrances=reports,independent_native_tail_pose_checks=checks,first_contact_tick=12,combat_values_match_ticks=54)
(O.parent/'entry-script-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
