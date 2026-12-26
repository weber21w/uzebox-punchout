"""Report parity and deviations; discrepancies are findings, not asserted parity."""
from pathlib import Path
import csv,json,collections
from capture_bout_intros import capture
from PIL import Image
R=Path(__file__).resolve().parents[1];O=R/'build/fidelity-reference'
b=(O/'joe-ram.bin').read_bytes();assert len(b)==3600*2048
rows=[b[i:i+2048] for i in range(0,len(b),2048)]
start=next(i for i,r in enumerate(rows) if r[0x300]==1)
data=capture(0);positions=data['positions']
scores=[]
for offset in range(max(0,start-data['duration']-4),start-data['duration']+6):
 good=sum(tuple(rows[offset+t][a] for a in (0xb0,0xb1,0xa1,0x61))==tuple(v) for t,*v in positions)
 scores.append((good,offset))
matched,offset=max(scores)
original_music=[(i-offset,r[0xf2]) for i,r in enumerate(rows) if offset<=i<=start and r[0xf2] and (i==0 or rows[i-1][0xf2]!=r[0xf2])]
core=list(csv.DictReader((O/'port-joe.csv').open()))
nes_hit=next((i,rows[i-1][0x391]-r[0x391]) for i,r in enumerate(rows) if i>start and r[0x391]<rows[i-1][0x391])
port_hit=next((int(r['frame']),int(prev['health'])-int(r['health'])) for r,prev in zip(core[1:],core) if int(r['health'])<int(prev['health']))
seconds=[i-start for i,r in enumerate(rows) if start<i<start+800 and r[0x305]!=rows[i-1][0x305]]
port_seconds=[int(r['frame'])+1 for r,prev in zip(core[1:],core) if int(r['frame'])<800 and r['clock_sec']!=prev['clock_sec']]
pixel_samples=[]
for t,raw in data['frames'][:-1]:
 path=O/f'joe-{offset+t}.png'
 if not path.exists():continue
 im=Image.open(path).convert('RGB');assert im.size==(256,224)
 nes=list(im.crop((8,0,248,224)).get_flattened_data());port=raw[8*240:]
 pairs=collections.defaultdict(collections.Counter)
 for a,b in zip(nes,port):pairs[a][b]+=1
 mapping={a:cnt.most_common(1)[0][0] for a,cnt in pairs.items()}
 mismatch=sum(mapping[a]!=b for a,b in zip(nes,port))
 pixel_samples.append({'frame':t,'mismatches':mismatch,'pixels':len(port)})
report={'scope':'Glass Joe round 1 only. NES natural boot/controller trace versus host portable fight core and exported intro; not an AVR runtime comparison. RNG is not synchronized.',
 'intro':{'matched_pose_samples':matched,'total_pose_samples':len(positions),'offset':offset,'original_music_requests':original_music,'exported_music_requests':data['events'],'music_requests_match':original_music==[tuple(x) for x in data['events']]},
 'pixels':{'method':'Crop NES to x8..247, y8..231; compare with same region in export. Per-frame majority color mapping removes palette differences but can hide color errors. Sprite limits and screen/RAM phase can differ. Diagnostic only, not pixel-exact certification.','samples':pixel_samples},
 'clock':{'nes_first_second_changes':seconds[:10],'nes_mean_frames_per_second_before_opening':(seconds[-1]-seconds[0])/(len(seconds)-1),'port_first_second_changes':port_seconds[:10],'port_mean_frames_per_second_before_opening':(port_seconds[-1]-port_seconds[0])/(len(port_seconds)-1)},
 'opening':{'nes_frame':next(i-start for i,r in enumerate(rows) if i>=start and r[0x90]==25),'port_frame':next(int(r['frame']) for r in core if int(r['state'])==25)},
 'first_clean_hit':{'nes_frame':nes_hit[0]-start,'nes_damage':nes_hit[1],'port_frame':port_hit[0],'port_damage':port_hit[1]},
 'priorities':['Extend clock/damage reference coverage to remaining opponents and rounds.','Resolve remaining first-hit timing differences with synchronized RNG and neutral-state alignment.','Verify hit/block/dodge/star windows and hurt recovery with controlled inputs.','Measure normal Bull charge/KO upper bounds from actual FCEUX gameplay.','Then address intro cadence/handoff and small presentation differences.']}
assert seconds==port_seconds,'Early displayed clock diverges from FCEUX'
assert nes_hit[1]==port_hit[1],'Clean-hit damage diverges from FCEUX'
assert matched==len(positions),'Exported intro position/pose regression'
assert original_music==[tuple(x) for x in data['events']],'Exported intro music-request regression'
(O/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='pixels'},indent=2))
