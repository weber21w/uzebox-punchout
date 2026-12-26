"""Execute the raster's pixel-loop instructions for every legal span width."""
from pathlib import Path
import json
W=Path(__file__).resolve().parent
source=((W.parent/'src/native_intro_raster.inc') if W.name=='tools' else W/'native_intro_raster.inc').read_text()
source=source[source.index(' tst r16'):source.index(' sbi _SFR_IO_ADDR(PORTA),4',source.index(' tst r16'))]
ops=[];labels={}
for line in source.splitlines():
 line=line.strip()
 if line.endswith(':'):labels[line[:-1]]=len(ops)
 elif line:ops.append(line)

def execute(left,count):
 r={f'r{i}':0 for i in range(32)};r.update(r16=left,r17=count,r21=80-left-count,r15=71,r20=71,r2=1)
 r.update(ZH=0,ZL=0);clock=0;pc=0;zero=False;index=0;output=[]
 while pc<len(ops):
  line=ops[pc];pc+=1;name,_,args=line.partition(' ');args=args.split(',')
  if name=='WAIT':clock+=int(args[1])
  elif name=='nop':clock+=1
  elif name=='tst':zero=r[args[0]]==0;clock+=1
  elif name=='dec':r[args[0]]=(r[args[0]]-1)&255;zero=r[args[0]]==0;clock+=1
  elif name=='inc':r[args[0]]=(r[args[0]]+1)&255;zero=r[args[0]]==0;clock+=1
  elif name=='clr':r[args[0]]=0;zero=True;clock+=1
  elif name=='mov':r[args[0]]=r[args[1]];clock+=1
  elif name=='in':r[args[0]]=index;index+=1;clock+=1
  elif name=='out':
   if args[0]=='VIDEO_PORT':output.append((clock,r[args[1]]))
   clock+=1
  elif name=='ld':r[args[0]]=(r['ZL']*3+r['ZH'])&255;clock+=2
  elif name in ('breq','brne'):
   take=zero if name=='breq' else not zero
   clock+=2 if take else 1
   if take:pc=labels[args[0]]
  elif name=='rjmp':pc=labels[args[0]];clock+=2
  else:raise AssertionError(line)
 assert len(output)==241,(left,count,len(output))
 assert output[0][0]==8,(left,count,output[0])
 assert all(b[0]-a[0]==6 for a,b in zip(output,output[1:])),(left,count)
 expected=[71]*(left*3)+[(i*3+c)&255 for i in range(count) for c in (1,2,3)]+[71]*((80-left-count)*3)+[0]
 assert [v for t,v in output]==expected,(left,count)

cases=0
for left in range(80):
 for count in range(1,81-left):execute(left,count);cases+=1
report=dict(passed=True,span_combinations=cases,pixels_per_line=240,clocks_per_pixel=6)
O=W.parent/'default/native-raster-prototype' if W.name=='tools' else W/'native-raster-build'
O.mkdir(parents=True,exist_ok=True)
(O/'pixel-cycle-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
