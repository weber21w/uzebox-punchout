from pathlib import Path
import sys,json
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import read_headers,make_memory,call_dispatch_routine,le16
rom=read_ines(R/'assets/punchout.nes')
for h in read_headers(rom.prg)[:14]:
 if h.raw_match not in (5,6,9):continue
 table=(R/f'default/playable/PF{h.raw_match:02}.DAT').read_bytes()[64:320]
 for outcome in (1,2,3,4):
  for code in range(3,28):
   m=make_memory(rom.prg,h);ptr=le16(m,le16(m,0x8002+h.matchup)+code*2)
   if not 0x8000<=ptr<0xa000:continue
   m[0x90]=code;m[0x94]=ptr&255;m[0x95]=ptr>>8;m[0xb0]=135;m[0xb1]=182;m[0x581]=12;m[0xbc]=1
   seen=set();sels=[]
   for step in range(600):
    key=bytes(m[0x90:0xa0])+bytes(m[0xb4:0xba])+bytes(m[0x4a:0x50])
    if key in seen:break
    seen.add(key)
    if m[0x98]&128:m[0x98]=outcome
    try:call_dispatch_routine(m,0xc550,30000)
    except Exception:break
    sel=m[0xa1]
    if not sels or sels[-1]!=sel:sels.append(sel)
    if m[0x90]&128:break
   missing=sorted({x for x in sels if table[x]==255})
   if missing or (h.raw_match==5 and code==25):print(h.raw_match,code,outcome,'selectors',sels,'missing',missing,'end',m[0x90],m[0x4a])
