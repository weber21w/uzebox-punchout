"""Native fatal-reaction scripts must never request a missing resident pose."""
from pathlib import Path
import json
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import read_headers,make_memory,call_dispatch_routine,le16
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
rom=read_ines(R/'assets/punchout.nes');cases=[]
for h in read_headers(rom.prg)[:14]:
 pf=(O/f'PF{h.raw_match:02}.DAT').read_bytes()
 for code in (2,13,14,15,16):
  m=make_memory(rom.prg,h);m[0xA0]=128;m[0xA1]=0;call_dispatch_routine(m,0xC890)
  ptr=le16(m,le16(m,0x8002+h.matchup)+code*2)
  if not 0x8000<=ptr<0xA000:continue
  m[0x90]=code;m[0x94]=ptr&255;m[0x95]=ptr>>8;m[0xB0]=135;m[0xB1]=182;m[0x581]=12
  m[5]=1;m[0x91]=128;m[0x92]=1;seen=set()
  for step in range(550):
   if step==300:m[0xBB]=3
   call_dispatch_routine(m,0xC4E7,30000)
   if m[0xA0]:call_dispatch_routine(m,0xC890,300000)
   sel=m[0xA1];seen.add(sel)
   assert pf[64+sel]<pf[10],(h.raw_match,code,step,sel,'missing resident pose')
  cases.append(dict(match=h.raw_match,code=code,selectors=sorted(seen)))
 print(h.raw_match,'all fatal reaction selectors resident',flush=True)
report=dict(passed=True,cases=cases,updates=550*len(cases))
(O/'knockdown-selector-validation.json').write_text(json.dumps(report,indent=2))
print('PASS',len(cases),'scripts',report['updates'],'updates')
