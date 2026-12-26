"""Check the linked audio publication fits a short VSYNC interrupt window."""
from pathlib import Path
import re,subprocess,json
from avr_tools import tool
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
s=subprocess.check_output([tool('avr-objdump'),'-d',str(O/'Playable.elf')],text=True)
nm=subprocess.check_output([tool('avr-nm'),'-S',str(O/'Playable.elf')],text=True)
entry=next(line.split() for line in nm.splitlines() if line.split()[-1]=='publish')
start=int(entry[0],16);end=start+int(entry[1],16)
rows=[]
for line in s.splitlines():
 m=re.match(r'\s*([0-9a-f]+):\s+(?:[0-9a-f]{2}\s+)+([a-z]+)\s*(.*)',line)
 if m and start<=int(m[1],16)<end:rows.append((int(m[1],16),m[2],m[3]))
a=next(i for i,row in enumerate(rows) if row[1]=='cli')
b=next(i for i,row in enumerate(rows[a:],a) if row[1]=='out' and row[2].startswith('0x3f'))
rows=rows[a:b+1];index={row[0]:i for i,row in enumerate(rows)}
cost={'cli':1,'ldi':1,'ld':2,'ldd':2,'lds':2,'st':2,'sts':2,'movw':1,'subi':1,'sbci':1,'sbiw':2,'adiw':2,'cpi':1,'cpc':1,'brne':1,'out':1}
cycles=sum(cost[op] for _,op,_ in rows)
# The source copies two four-byte pulses and a three-byte triangle. GCC may unroll any of them.
source=(R/'src/PlayableAudio.c').read_text()
assert source.count('for(uint8_t i=0;i<4;++i)')==2
assert 'for(uint8_t i=0;i<3;++i)po_audio_controls[8+i]=tri[i]' in source
loops=0
for i,(_,op,args) in enumerate(rows):
 if op=='brne':
  target=index[int(re.search(r'; 0x([0-9a-f]+)',args)[1],16)];assert target<i
  iterations=int(re.search(r', 0x([0-9A-Fa-f]+)',next(v[2] for v in rows[target:i] if v[1]=='cpi'))[1],16)
  cycles+=(iterations-1)*sum(cost[v[1]] for v in rows[target:i+1])+iterations-1;loops+=1
assert loops<=3 and cycles<=300,(cycles,loops)
report=dict(passed=True,interrupts_disabled_cycles=cycles,maximum_allowed_cycles=300,short_vsync_window=True)
(O/'audio-publish-validation.json').write_text(json.dumps(report,indent=2));print(report)
