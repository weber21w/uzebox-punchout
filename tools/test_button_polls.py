"""Compare all button history flags with the original $B001 poll helper."""
import json,subprocess
from pathlib import Path
from screen_capture import CPU,prg
from fuzz_fight_reactions import source_digest

R=Path(__file__).resolve().parents[1];O=R/'build/button-polls';O.mkdir(exist_ok=True)
source=(R/'src/PunchOutMacActionVM.c').read_text()
poll=source[source.index('static void PollGroup('):source.index('u8 PO_MacActionVM_FrameInput(')]
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutMacActionVM.h"
'''+poll+r'''
int main(void){
 u8 ram[2048];unsigned char buttons[]={0,255,128,64,16,8,1,4,192};
 _setmode(_fileno(stdout),_O_BINARY);
 for(unsigned old=0;old<2;old++)for(unsigned history=0;history<256;history++)for(unsigned b=0;b<sizeof(buttons);b++){
  memset(ram,0,sizeof(ram));
  for(unsigned g=0;g<4;g++){ram[0xD2+g*2]=old?((u8[]){15,128,64,16})[g]:0;ram[0xD3+g*2]=history;}
  PO_MacActionVM_PollDirection(ram,sizeof(ram),buttons[b]);fwrite(ram+0xD2,1,8,stdout);
 }return 0;
}''')
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-ffunction-sections','-fdata-sections','-Wl,--gc-sections',
 '-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
actual=subprocess.check_output([str(O/'test.exe')]);expected=bytearray()
m=bytearray(65536);m[0xa000:]=prg[13*8192:];masks=(15,128,64,16)
for old in (0,1):
 for history in range(256):
  for buttons in (0,255,128,64,16,8,1,4,192):
   for group,mask in enumerate(masks):
    address=0xd2+group*2;m[address]=mask if old else 0;m[address+1]=history
    c=CPU(m);c.pc=0xb001;c.a=buttons&mask;c.x=group*2;c.depth=1;c.push(0x6f);c.push(0xff)
    for _ in range(100):
     if c.pc==0x7000:break
     c.step()
    else:raise AssertionError('ROM poll did not return')
   expected+=m[0xd2:0xda]
assert actual==expected,'Button polling differs from ROM'
report=dict(passed=True,group_transitions=18432,all_history_values=True,source_sha256=source_digest())
(O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
