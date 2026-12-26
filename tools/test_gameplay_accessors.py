"""Exhaustively compare optimized gameplay access with the general RAM mapper."""
import json,subprocess
from pathlib import Path
from test_live_fight_graphics_bridge import write_stubs

R=Path(__file__).resolve().parents[1];O=R/'build/gameplay-accessors'
O.mkdir(parents=True,exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
source=(R/'src/PunchOutGameplayRam.c').read_text().split('/* Three RORs',1)[0]
fixture=r'''
#include <assert.h>
#include <string.h>
static unsigned char actual[65552],expected[65552];
static unsigned char reference_read(unsigned char *r,unsigned size,unsigned addr){
 if(addr>=size)return 0;
#ifdef PO_PACKED_BYTES
 return PO_PackedRead(r,addr);
#else
 return r[addr];
#endif
}
static void reference_write(unsigned char *r,unsigned size,unsigned addr,unsigned char value){
 if(addr>=size)return;
#ifdef PO_PACKED_BYTES
 PO_PackedWrite(r,addr,value);
#else
 r[addr]=value;
#endif
}
int main(void){
 const unsigned sizes[]={0,1,255,256,512,816,1024,1536,2048,65535};
 for(unsigned s=0;s<sizeof sizes/sizeof sizes[0];s++){
  unsigned size=sizes[s];
  for(unsigned a=0;a<sizeof actual;a++)actual[a]=expected[a]=(a*37+s*19)&255;
  for(unsigned a=0;a<65536;a++){
   assert(RamRead8(actual,size,a)==reference_read(expected,size,a));
   unsigned char value=(a*17+s+1)&255;
   RamWrite8(actual,size,a,value);reference_write(expected,size,a,value);
   assert(RamRead8(actual,size,a)==reference_read(expected,size,a));
  }
  assert(!memcmp(actual,expected,sizeof actual));
 }
 return 0;
}'''
(O/'test.c').write_text(source+fixture)
for name,packed in (('native',False),('packed',True)):
 cmd=['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-I'+str(O),'-I'+str(R/'src')]
 if packed:cmd+=['-include',str(R/'default/playable/PlayableStorage.h')]
 cmd+=[str(O/'test.c'),'-o',str(O/(name+'.exe'))]
 subprocess.run(cmd,check=True);subprocess.run([str(O/(name+'.exe'))],check=True)
report=dict(passed=True,addresses_per_layout=65536,ram_sizes=10,native_and_packed=True,
 read_write_cases=1310720,invalid_holes_and_size_bounds=True,full_buffer_and_canaries_match=True)
(O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
