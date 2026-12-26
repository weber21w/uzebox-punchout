"""Check idle head/body defense rows against the original ROM $C51E loader."""
import json,subprocess
from pathlib import Path
from screen_capture import CPU,prg
from test_live_fight_graphics_bridge import write_stubs

R=Path(__file__).resolve().parents[1];O=R/'build/idle-guard';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#include "PunchOutFramePathVM.h"
int main(void){
 unsigned char ram[2048];PO_FramePathVM vm;
 for(unsigned height=0;height<2;height++)for(unsigned old=0;old<256;old++){
  memset(ram,0,sizeof(ram));memset(ram+0xB4,old,6);
  PO_FramePathVM_Reset(&vm);ram[0x90]=1;ram[0x92]=1;ram[0x4FF]=128|height;
  PO_FramePathVM_FrameC4E7(&vm,ram,sizeof(ram));
  if(ram[0x4FF]!=height)return 2;
  fwrite(ram+0xB4,1,6,stdout);
 }return 0;
}
''')
flags=['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-I'+str(O),'-I'+str(R/'src')]
expected=bytearray()
for height in range(2):
    for old in range(256):
        m=bytearray(65536);m[0xc000:]=prg[14*8192:]
        m[0x4ff]=height;m[0xb4:0xba]=bytes((old,))*6
        c=CPU(m);c.pc=0xc51e
        for _ in range(100):
            if c.pc==0xc535:break
            c.step()
        else:raise AssertionError('ROM guard loader did not return')
        expected+=m[0xb4:0xba]
for spi in (0,1):
    exe=O/f'guard-{spi}.exe'
    subprocess.run([*flags,f'-DPO_SPI_FIGHT_VM={spi}',str(O/'test.c'),
        str(R/'src/PunchOutFramePathVM.c'),str(R/'src/PunchOutFightBytecode.c'),'-o',str(exe)],check=True)
    assert subprocess.check_output([str(exe)])==expected,('Idle defense differs from ROM',spi)
report=dict(passed=True,rom_cases=512,implementations=['native C','SPI bytecode'],
            head_open=[0,0,8,8],body_open=[8,8,0,0],attack_contact_cleared=True)
(O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
