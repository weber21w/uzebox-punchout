from pathlib import Path
import subprocess
R=Path(__file__).resolve().parents[1];T=R/'default/playable/recovery-test';T.mkdir(exist_ok=True)
h=r'''
#include <stdio.h>
#include <assert.h>
#include "PunchOutCore.h"
static PunchOutCore c;static PunchOutRenderState f;
int main(void){for(unsigned match=0;match<14;++match){
 PO_Init(&c);PO_StartMatch(&c,match);PO_SetInput(&c,0);
 for(unsigned n=0;n<2;++n)PO_Frame(&c,&f);
 printf("%u: valid=%u selector=%u y=%u delay=%u\n",match,f.fight_graphics_valid,f.fight_graphics_a1,f.fight_graphics_b1,PO_RamRead8(&c,0x92));
 if(!f.fight_graphics_valid || f.fight_graphics_b1<150)return 1;
 }return 0;}
'''
(T/'idle-start.c').write_text(h)
sources=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
exe=T/'idle-start.exe'
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,sources),str(T/'idle-start.c'),'-o',str(exe)],check=True)
subprocess.run([str(exe)],check=True)
