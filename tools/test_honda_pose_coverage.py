"""Dodge/high-counter replay must have resident art for every Honda pose."""
from pathlib import Path
import subprocess,json
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import read_headers,make_memory,call_dispatch_routine

R=Path(__file__).resolve().parents[1];O=R/'build/honda-pose-coverage';O.mkdir(parents=True,exist_ok=True)
code=r'''#include <stdio.h>
#include <string.h>
#include "PunchOutCore.c"
static PunchOutCore c;static PunchOutRenderState f;
static unsigned char before[2048],used[256];
int main(){
 for(int match=2;match<=7;match+=5){
  PO_Init(&c);PO_StartMatch(&c,match);memset(used,0,256);int saved=0;
  for(int t=0;t<2400;t++){
   unsigned b=t%80<16?PO_INPUT_LEFT:t%80<32?PO_INPUT_UP|PO_INPUT_A:t%80<40?0:t%80<56?PO_INPUT_UP|PO_INPUT_B:0;
   /* Keep the replay running through repeated counters; outcomes and
    * graphics still come from the real interpreter/contact path. */
   c.ram[0x390]=c.ram[0x391]=96;c.ram[0x398]=96;c.ram[0x323]=c.ram[0x324]=9;
   memcpy(before,c.ram,2048);PO_SetInput(&c,b);PO_Frame(&c,&f);
   if(f.fight_graphics_valid)used[f.fight_graphics_a1]=1;
   if(match==2 && !saved && c.ram[0xa1]==0xc8){
    FILE *p=fopen(BEFORE_PATH,"wb");fwrite(before,1,2048,p);fclose(p);
    p=fopen(AFTER_PATH,"wb");fwrite(c.ram,1,2048,p);fclose(p);saved=1;
   }
  }
  for(int a=0;a<256;a++)if(used[a])printf("%d %d\n",match,a);
 }
}'''
code=code.replace('BEFORE_PATH',json.dumps((O/'before.bin').as_posix())).replace('AFTER_PATH',json.dumps((O/'after.bin').as_posix()))
(O/'test.c').write_text(code)
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_ATLAS_RENDERER=1','-DPO_DIAGNOSTICS=0','-I'+str(R/'default/playable/host-test'),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(O/'test.exe')],check=True)
trace=subprocess.check_output([str(O/'test.exe')],text=True);seen={2:set(),7:set()}
for line in trace.splitlines():
    match,selector=map(int,line.split());seen[match].add(selector)
for match,selectors in seen.items():
    b=(R/f'default/playable/PF{match:02}.DAT').read_bytes()
    assert all(b[64+s]!=255 for s in selectors),(match,[hex(s) for s in selectors if b[64+s]==255])
assert {0x1a,0xc8,0xca}<=seen[2],seen[2]
# The first pending-star reaction follows the original $C4E7 branch.
rom=read_ines(R/'assets/punchout.nes');h=next(h for h in read_headers(rom.prg) if h.raw_match==2)
m=make_memory(rom.prg,h);m[:2048]=(O/'before.bin').read_bytes();expected=(O/'after.bin').read_bytes()
call_dispatch_routine(m,0xc4e7)
assert all(m[a]==expected[a] for a in (0x90,0x91,0x92,0x93,0x94,0x95,0xa1))
assert m[0xa1]==0xc8
report=dict(passed=True,updates_per_fight=2400,selectors={str(k):sorted(v) for k,v in seen.items()},missing_selectors=[],native_pending_star_branch=True,added_selectors=[26,200,202],scope='Host fight replay with atlas flags; health/hearts replenished only to sustain the scenario. One native interpreter branch compared; not whole-fight TAS parity.')
(R/'default/playable/honda-pose-coverage-validation.json').write_text(json.dumps(report,indent=2));print(report)
