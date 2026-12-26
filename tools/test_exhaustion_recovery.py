"""Compare the production exhaustion adjustment with original ROM $84B9.

Both refill modes, capped hit penalties, dodges, zero and signed wraparound.
The port commits the queued heart digits immediately, so compare those digits
and the resulting displayed digits, not the original HUD's draw handshake.
"""
import json,subprocess,os,hashlib
from pathlib import Path
from avr_tools import host_compiler
from capture_bout_intros import CPU,prg
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'build/exhaustion-recovery'
O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
(O/'test.c').write_text(r'''
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include "Reward.c"
int main(void){
#ifdef _WIN32
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
 unsigned char r[2048],input[8],out[10];
 while(fread(input,1,8,stdin)==8){
  memset(r,0,sizeof r);
  unsigned addresses[]={0x328,0x329,0x32a,0x32d,0x32e,0x32f,0x330};
  for(unsigned i=0;i<7;i++)RamWrite8(r,sizeof r,addresses[i],input[i]);
  r[0x36]=128;
  RecoverHearts(r,sizeof r,input[7]);
  unsigned selected[]={0xbc,0x36,0x328,0x329,0x32a,0x321,0x322,0x323,0x324};
  for(unsigned i=0;i<9;i++)out[i]=RamRead8(r,sizeof r,selected[i]);
  fwrite(out,1,9,stdout);
 }
 return 0;
}''')
inputs=bytearray();expected=bytearray();cases=0
base=bytearray(65536);base[0x8000:0xa000]=prg[7*8192:8*8192]
for cap in (32,48,64,96):
 for mode in (0,1):
  for meter in range(cap+1):
   for adjustment in (0,16,32,64,128,224,240,255):
    data=bytes((meter,mode,cap,2,5,0,7,adjustment));inputs+=data
    m=bytearray(base)
    for a,v in zip((0x328,0x329,0x32a,0x32d,0x32e,0x32f,0x330),data):m[a]=v
    m[0x36]=128;c=CPU(m);c.a=adjustment;c.call(0x84b9)
    expected+=bytes(m[a] for a in (0xbc,0x36,0x328,0x329,0x32a,0x321,0x322,0x321,0x322));cases+=1
reports=[]
for packed in (False,True):
 source=R/('default/playable' if packed else 'src')
 (O/'Reward.c').write_bytes((source/'PunchOutRewardVM.c').read_bytes())
 args=[host_compiler(),'-std=c99','-O2','-DPO_DIAGNOSTICS=0','-I'+str(O),'-I'+str(source),'-I'+str(R/'src')]
 args += [str(O/'test.c'),str(source/'PunchOutGameplayRam.c'),'-o',str(O/'test.exe')]
 subprocess.run(args,check=True)
 actual=subprocess.check_output([str(O/'test.exe')],input=inputs)
 assert len(actual)==len(expected)
 for i in range(cases):assert actual[i*9:(i+1)*9]==expected[i*9:(i+1)*9],(packed,list(inputs[i*8:(i+1)*8]),list(expected[i*9:(i+1)*9]),list(actual[i*9:(i+1)*9]))
 reports.append(dict(packed=packed,cases=cases))
report=dict(passed=True,layouts=reports,scope=__doc__.strip())
from pose_avr_test_cpu import load,run
linked=Path(os.environ.get('PUNCHOUT_PROBE_DIR',str(R/'default/training-runtime')))
program,symbols=load(linked/'Playable.elf')
entry=symbols[next(n for n in symbols if n.startswith('RecoverHearts.'))]
cycles=[]
for i in range(cases):
 data=inputs[i*8:(i+1)*8];base=0x69e;mem=bytearray(65536)
 for a,v in zip((0x128,0x129,0x12a,0x12d,0x12e,0x12f,0x130),data):mem[base+a]=v
 mem[base+0x36]=128
 result=run(program,entry,mem,0,0,0,0,registers={24:base&255,25:base>>8,22:data[7]})
 actual=bytes(mem[base+a] for a in (0xbc,0x36,0x128,0x129,0x12a,0x121,0x122,0x123,0x124))
 assert actual==expected[i*9:(i+1)*9],('AVR',list(data),list(actual),list(expected[i*9:(i+1)*9]))
 assert set(result[3])<=set(base+a for a in (0xbc,0x36,0x128,0x121,0x122,0x123,0x124))
 cycles.append(result[1])
report.update(linked_avr_cases=cases,abi_preserved=True,cycles=[min(cycles),max(cycles)],elf_sha256=hashlib.sha256((linked/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((linked/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(linked/'exhaustion-recovery-validation.json').write_text(json.dumps(report,indent=2)+'\n')
(O/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
