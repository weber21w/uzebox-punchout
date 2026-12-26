"""Export constant match initialization writes; preserve all untouched bytes.

The packed host layout is checked against the linked AVR core size. Each
initializer is compared with PO_StartMatch on uniform and random prior states.
"""
from pathlib import Path
import json,re,shutil,subprocess,struct,hashlib,os,sys
R=Path(__file__).resolve().parents[1];P=R/'default/playable';O=R/'build/match-initializers'
O.mkdir(parents=True,exist_ok=True)
for p in P.glob('*.h'):shutil.copyfile(p,O/p.name)
shutil.copytree(P/'host-test/avr',O/'avr',dirs_exist_ok=True)
shutil.copyfile(P/'host-test/uzebox.h',O/'uzebox.h')
files=[]
for p in (R/'src').glob('PunchOut*.c'):
    if any(n in p.name for n in ('Native','MacSequence','Input','RenderStub')):continue
    s=p.read_text()
    s=re.sub(r'(po->ram|ram)\[([^\]]+)\]\s*=\s*([^;]+);',r'PO_PackedWrite(\1, \2, \3);',s)
    s=re.sub(r'(po->ram|ram)\[([^\]]+)\]',r'PO_PackedRead(\1, \2)',s)
    s=s.replace('memset(po->ram, 0, PO_RAM_SIZE)','memset(po->ram, 0, PO_PACKED_BYTES)')
    q=O/p.name;q.write_text('#include "PlayableStorage.h"\n'+s);files.append(str(q))
fixture=r'''#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include "PlayableStorage.h"
#include "PunchOutCore.h"
static PunchOutCore a,b,old,actual,expected;
static unsigned random_state=0xc0123456;
static unsigned char random_byte(void){random_state^=random_state<<13;random_state^=random_state>>17;random_state^=random_state<<5;return random_state;}
int main(int argc,char **argv){
 assert(argc==2);unsigned cases=0,bytes_written=0,preserved=0;
 unsigned pointer=offsetof(PunchOutCore,bank0_framecmd_vm)+offsetof(PO_FrameCommandVM,stream);
 unsigned target_size=sizeof a-sizeof(void*)+2;
 for(int match=0;match<14;match++){
  memset(&a,0xa5,sizeof a);memset(&b,0x5a,sizeof b);
  PO_StartMatch(&a,match);PO_StartMatch(&b,match);
  assert(a.bank0_framecmd_vm.stream==0 && b.bank0_framecmd_vm.stream==0);
  unsigned char *ap=(unsigned char*)&a,*bp=(unsigned char*)&b;
  for(unsigned i=0;i<sizeof a;i++)if(ap[i]!=bp[i])assert(ap[i]==0xa5 && bp[i]==0x5a);
  for(int trial=0;trial<1280;trial++){
   unsigned char *op=(unsigned char*)&old,*ep=(unsigned char*)&expected;
   for(unsigned i=0;i<sizeof a;i++)op[i]=trial<256?trial:random_byte();
   actual=expected=old;PO_StartMatch(&actual,match);
   for(unsigned i=0;i<sizeof a;i++)if(ap[i]==bp[i])ep[i]=ap[i];
   assert(!memcmp(&actual,&expected,sizeof actual));cases++;
  }
  char name[1024];snprintf(name,sizeof name,"%s/init-%02d.bin",argv[1],match);
  FILE *f=fopen(name,"wb");assert(f);
  for(unsigned i=0;i<target_size;){
   unsigned host=i+(i>=pointer+2?sizeof(void*)-2:0);
   if(ap[host]!=bp[host]){i++;preserved++;continue;}
   unsigned start=i;
   while(i<target_size && i-start<255){host=i+(i>=pointer+2?sizeof(void*)-2:0);if(ap[host]!=bp[host])break;i++;}
   fputc(start&255,f);fputc(start>>8,f);fputc(i-start,f);
   for(unsigned at=start;at<i;at++)fputc(ap[at+(at>=pointer+2?sizeof(void*)-2:0)],f);
   bytes_written+=i-start;
  }
  fputc(255,f);fputc(255,f);fputc(0,f);fclose(f);
 }
 printf("{\"passed\":true,\"cases\":%u,\"core_size\":%u,\"host_size\":%u,\"null_pointer_offset\":%u,\"rng_offset\":%u,\"constant_bytes\":%u,\"preserved_bytes\":%u}\n",cases,target_size,(unsigned)sizeof a,pointer,(unsigned)offsetof(PunchOutCore,rng),bytes_written,preserved);
}'''
(O/'export.c').write_text(fixture)
compiler=os.environ.get('HOST_CC') or shutil.which('gcc') or 'C:/mingw32/bin/gcc.exe'
subprocess.run([compiler,'-std=c99','-O2','-fpack-struct=1','-fsigned-char','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-DPO_DIAGNOSTICS=0','-I'+str(O),*files,str(O/'export.c'),'-o',str(O/'export.exe')],check=True)
result=json.loads(subprocess.check_output([str(O/'export.exe'),str(O)],text=True))
linked=[line.split() for line in (P/'symbols.txt').read_text().splitlines()]
core=next(v for v in linked if v[-1]=='core' or v[-1].startswith('core.lto_priv.'))
assert result['core_size']==int(core[1],16),(result,core)
result['source_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((R/'src').glob('PunchOut*.[ch]'))}
(O/'validation.json').write_text(json.dumps(result,indent=2));print(result)
if '--no-crowd-refresh' in sys.argv:
    raise SystemExit(0)
for match in range(14):
    path=R/f'default/crowd-playable/CW{match:02}.DAT'
    if not path.exists():continue
    data=bytearray(path.read_bytes());end=512+data[8]*32+3840+data[10]*896
    data=data[:end];struct.pack_into('<H',data,32,end)
    data+=(O/f'init-{match:02}.bin').read_bytes();data+=bytes((-len(data))%512)
    struct.pack_into('<I',data,4,len(data));path.write_bytes(data)
    entry=json.loads((P/'resident-entrances.json').read_text())[match]
    from compact_bout_intros import crowd_tail_capacity
    assert len(data)<=crowd_tail_capacity(match)
    report_path=path.with_name(f'crowd-{match:02}.json')
    if report_path.exists():
        report=json.loads(report_path.read_text());report['bytes']=len(data)
        report['initializer_bytes']=(O/f'init-{match:02}.bin').stat().st_size
        report_path.write_text(json.dumps(report,indent=2))
crowd=R/'default/crowd-playable'
reports=[crowd/f'crowd-{i:02}.json' for i in range(14)]
if all(p.exists() for p in reports):(crowd/'crowd-assets.json').write_text(json.dumps([json.loads(p.read_text()) for p in reports],indent=2))
