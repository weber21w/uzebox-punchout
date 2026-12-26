"""Compare live frame-command dispatches with the original 6502 routines."""
from pathlib import Path
import subprocess,json
from extract_live_fight_graphics_states import read_headers,make_memory,call_dispatch_routine,le16
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/script-parity';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
prg=(R/'assets/punchout.nes').read_bytes()[16:131088]
inputs=bytearray();expected=[];labels=[]
for h in read_headers(prg)[:14]:
 for code in (1,0x15,0x16,0x17,0x18):
  m=make_memory(prg,h);table=le16(m,0x8002+h.matchup);ptr=le16(m,table+code*2)
  if not 0x8000<=ptr<0xA000:continue
  m[0x90]=code;m[0x94]=ptr&255;m[0x95]=ptr>>8;m[0xB0]=135;m[0xB1]=182;m[0x581]=12
  seen=set()
  for step in range(180):
   key=bytes(m[0x90:0xA0])+bytes(m[0xB4:0xBA])
   if key in seen:break
   seen.add(key)
   # Contact handshake: exercise hit completion and let the original branch resume.
   if m[0x98]&128:m[0x98]=3
   m[0x92]=1
   before=bytes(m[:2048]);addr=le16(m,0x94)+m[0x93]
   try:call_dispatch_routine(m,0xC550,30000)
   except Exception:break
   inputs.extend(bytes((0,))+before);expected.append(bytes(m[:2048]));labels.append((h.opponent,code,step,hex(addr),hex(m[addr]),'dispatch'))
   for timer in (1,2):
    tick=bytearray(m);tick[:2048]=before;tick[0x92]=timer
    snapshot=bytes(tick[:2048])
    call_dispatch_routine(tick,0xC4E7,30000)
    inputs.extend(bytes((1,))+snapshot);expected.append(bytes(tick[:2048]));labels.append((h.opponent,code,step,hex(addr),timer,'tick'))
   if m[0x90]&128:break
(O/'input.bin').write_bytes(inputs)
headers='#include \"PunchOutFramePathVM.h\"\n'+''.join(f'#include "PunchOutBank{i}FrameCommands.h"\n' for i in range(6))
c=headers+"""
#include <stdio.h>
#include <fcntl.h>
#include <io.h>
static u8 r[2048];static PO_FrameCommandVM v;static PO_FramePathVM path;
int main(void){_setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);while(1){int mode=getchar();if(mode<0 || fread(r,1,2048,stdin)!=2048)break;PO_FrameCommandVM_Reset(&v);v.pending_stream_change=1;v.pending_stream_addr=r[0x94]|(r[0x95]<<8);v.pending_pc=r[0x93];switch(r[2]){
"""
for i in range(6):c+=f'case {i}: PO_Bank{i}FrameCommandsResolvePending(&v,r[3],r,2048); if(mode){{PO_FramePathVM_Reset(&path);if(PO_FramePathVM_FrameC4E7(&path,r,2048)!=PO_FRAMEPATH_RESULT_C4E7_TRIGGER)break;if(r[0x9A] && PO_FrameCommandVM_RepeatStep(&v,r,2048)!=PO_FRAMECMD_RESULT_COMMAND)break;}} PO_Bank{i}FrameCommandsRunTrigger(&v,r[3],r[0x90],r,2048);break;\n'
c+='}fwrite(r,1,2048,stdout);}return 0;}\n'
(O/'test.c').write_text(c)
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-I'+str(O),'-I'+str(R/'src'),str(R/'src/PunchOutFrameCommandVM.c'),str(R/'src/PunchOutFramePathVM.c'),*[str(R/f'src/PunchOutBank{i}FrameCommands.c') for i in range(6)],str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
actual=subprocess.check_output([str(O/'test.exe')],input=inputs)
errors=[]
for i,want in enumerate(expected):
 got=actual[i*2048:(i+1)*2048]
 diff=[(hex(a),want[a],got[a]) for a in (*range(0x90,0xA0),0xA0,0xA1,0xA2,0xB0,0xB1,*range(0xB4,0xBA)) if want[a]!=got[a]]
 if diff:errors.append((labels[i],diff))
report=dict(cases=len(expected),failures=len(errors),errors=errors)
(O/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(dict(cases=len(expected),failures=len(errors),first=errors[:8]),indent=2))
if errors:raise SystemExit(1)
