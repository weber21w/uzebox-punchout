"""Compile original $B069 timed writes and complete scheduler windows."""
from pathlib import Path
import re,json
from mini6502 import CPU
from extract_opponent_headers import MATCHES,read_prg,le16
R=Path(__file__).resolve().parents[1];prg=read_prg(R/'assets/punchout.nes')
class Memory(bytearray):
 def __setitem__(self,a,v):
  super().__setitem__(a,v)
  if isinstance(a,int) and hasattr(self,'writes') and (a==0x37 or 0x500<=a<0x600):self.writes[a]=v
arrays=[];report=[];bank_ptrs=[set() for _ in range(6)]
for match,(name,bank,record) in enumerate(MATCHES[:14]):
 ptr=le16(prg,bank*8192+record+14);profile=prg[bank*8192+ptr-0x8000:bank*8192+ptr-0x8000+96]
 combined=bytearray(6);unique={};rounds=[]
 for round in range(1,4):
  m=Memory(65536);m[0x8000:0xa000]=prg[bank*8192:(bank+1)*8192];m[0xa000:]=prg[13*8192:]
  m[0x5a0:0x600]=profile;m[0x31:0x35]=profile[72:76];m[0x30]=1;m[6]=round;cpu=CPU(m)
  blob=bytearray(profile);events=[]
  for timer in range(192,11,-1):
   m[0x311]=timer;m.writes={}
   for _ in range(32):
    before=bytes(m[0x31:0x33]);cpu.call(0xb069)
    if before==m[0x31:0x33]:break
   else:raise AssertionError((name,'profile loop'))
   if m.writes:
    selector=m.writes.pop(0x37,0);writes=sorted(m.writes.items())
    blob+=bytes((timer,selector,len(writes)))
    for a,v in writes:blob+=bytes((a-0x500,v))
    events.append(dict(second=192-timer,selector=selector,writes=writes))
   for row in (0,32,64,96):
    for off in (0,2):
     addr=le16(m,0x500+row+off)
     if addr:bank_ptrs[bank].add(addr)
  blob.append(0)
  key=bytes(blob)
  if key not in unique:unique[key]=len(combined);combined+=blob
  offset=unique[key];combined[(round-1)*2:(round-1)*2+2]=offset.to_bytes(2,'little')
  rounds.append(events)
 blob=combined;events=rounds[0]
 arrays.append('static const u8 timeline%d[] PROGMEM={%s};'%(match,','.join(map(str,blob))))
 report.append(dict(match=match,name=name,bytes=len(blob),events=events,rounds=rounds))
code='#include <avr/pgmspace.h>\n#include "PunchOutCore.h"\n'+ '\n'.join(arrays)
code+='\nstatic const u8 *Timeline(u8 match){switch(match){'+''.join('case %d:return timeline%d;'%(i,i) for i in range(14))+'default:return timeline0;}}\n'
code+=r'''
/* Offline records preserve the ROM's timed writes; the clock counts down. */
void PO_FightProfileFrame(PunchOutCore *po) {
 const u8 *data=Timeline(po->current_match);
 data+=pgm_read_word(data+(po->round-1)*2);
 u16 at=PO_RamRead8(po,0x31)|((u16)PO_RamRead8(po,0x32)<<8);
 if(!at || PO_RamRead8(po,0x30)!=po->round) {
  PO_RamWrite8(po,0x30,po->round);at=96;
  for(u8 i=0;i<96;++i)PO_RamWrite8(po,0x5A0+i,pgm_read_byte(data+i));
  PO_RamWrite8(po,0x36,0);
 }
 u8 timer=12+po->clock_min*60+po->clock_sec;
 while(pgm_read_byte(data+at) && timer<=pgm_read_byte(data+at)) {
  ++at;u8 selector=pgm_read_byte(data+at++),n=pgm_read_byte(data+at++);
  if(selector)PO_RamWrite8(po,0x37,selector);
  while(n--) {u8 dest=pgm_read_byte(data+at++);PO_RamWrite8(po,0x500+dest,pgm_read_byte(data+at++));}
 }
 PO_RamWrite8(po,0x31,at);PO_RamWrite8(po,0x32,at>>8);
}
'''
(R/'src/PunchOutFightProfile.c').write_text(code)
(R/'default/playable/profile-report.json').write_text(json.dumps(report,indent=2))
LEGACY_ENTRY_POINTS=[[38003, 38038, 38042, 38073, 38786, 38799, 38808, 38818, 38844, 38859], [36184, 36283, 36291, 36292], [37800, 37807, 37817, 37825, 37832, 38189, 38210, 38216], [40006, 40027, 40067, 40077, 40078, 40089, 40092, 40095, 40149, 40162, 40531, 40605], [39348, 39394, 39402, 39434, 39814, 39841, 39855, 39856, 39862], [39329, 39556, 40305, 40331, 40332, 40393, 40402, 40430, 40441, 40458]]
for bank in range(6):
 path=R/f'src/PunchOutBank{bank}Streams.c';old=path.read_text()
 bank_ptrs[bank].update(LEGACY_ENTRY_POINTS[bank])
 spans=[]
 for ptr in sorted(bank_ptrs[bank]):
  end=min(0xa000,ptr+128)
  if spans and ptr<=spans[-1][1]:spans[-1][1]=max(spans[-1][1],end)
  else:spans.append([ptr,end])
 prefix=f'#include <avr/pgmspace.h>\n#include "PunchOutBank{bank}Streams.h"\n'
 for i,(lo,hi) in enumerate(spans):prefix+='static const u8 pool%d[] PROGMEM={%s};\n'%(i,','.join(map(str,prg[bank*8192+lo-0x8000:bank*8192+hi-0x8000])))
 prefix+='static const u8 *GetStreamPtrByAddr(u16 a){\n'
 for i,(lo,hi) in enumerate(spans):prefix+=f' if(a>=0x{lo:04X} && a<0x{hi:04X})return pool{i}+a-0x{lo:04X};\n'
 prefix+=' return 0;\n}\n'
 start=old.index(f'u8 PO_Bank{bank}PatternHasData');end=old.index(f'u8 PO_Bank{bank}PatternHasStreamAddr',start)
 prefix+=old[start:end]
 prefix+=f'''u8 PO_Bank{bank}PatternHasStreamAddr(u8 matchup,u16 a) {{(void)matchup;return GetStreamPtrByAddr(a)!=0;}}
u8 PO_Bank{bank}PatternGetStreamLenByAddr(u8 matchup,u16 a) {{(void)matchup;return GetStreamPtrByAddr(a)?128:0;}}
u8 PO_Bank{bank}PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {{(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?pgm_read_byte(p):0;}}
'''
 tail=old.find(f'u8 PO_Bank{bank}PatternGetStreamLen(u8')
 if tail>=0:prefix+=old[tail:]
 path.write_text(prefix)
 print('bank',bank,'pattern bytes',sum(hi-lo for lo,hi in spans))
print('profile bytes',[v['bytes'] for v in report])
