from pathlib import Path
import os,re,random,json
R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',str(R/'default/playable')))
def code(path):
 s=path.read_text();a=s.index('\n#if APU_MIX_NOISE\n',s.index('update_sound:'));s=s[a:s.index('#endif',a)];s=re.sub(r'/\*.*?\*/','',s,flags=re.S);program=[];labels={}
 for line in s.splitlines():
  line=line.strip()
  if not line or line.startswith('#'):continue
  if line.endswith(':'):labels[line[:-1]]=len(program)
  else:
   op,*args=line.split(None,1);program.append((op,args[0].replace(' ','') if args else ''))
 return program,labels
def run(program,labels,mem):
 mem=dict(mem);regs={'r0':0,'ZH':0,'ZL':128};z=0;carry=0;t=0;cycles=0;ip=0
 def value(v):return regs[v] if v in regs else int(v,0)
 while ip<len(program):
  op,arg=program[ip];args=arg.split(',');cycles+=1
  if op=='lds':regs[args[0]]=mem[args[1]];cycles+=1
  elif op=='sts':mem[args[0]]=regs[args[1]];cycles+=1
  elif op=='ldi':regs[args[0]]=value(args[1])
  elif op=='mov':regs[args[0]]=regs[args[1]]
  elif op=='clr':regs[arg]=0;z=1
  elif op in ('inc','dec'):regs[arg]=(regs[arg]+(1 if op=='inc' else -1))&255;z=int(not regs[arg])
  elif op=='tst':z=int(not regs[arg])
  elif op=='andi':regs[args[0]]&=value(args[1]);z=int(not regs[args[0]])
  elif op=='cpi':carry=int(regs[args[0]]<value(args[1]));z=int(regs[args[0]]==value(args[1]))
  elif op=='bst':t=regs[args[0]]>>int(args[1])&1
  elif op=='bld':bit=int(args[1]);regs[args[0]]=(regs[args[0]]&~(1<<bit))|(t<<bit)
  elif op in ('lsr','ror'):
   v=regs[arg];regs[arg]=(v>>1)|((carry if op=='ror' else 0)<<7);carry=v&1
  elif op=='eor':regs[args[0]]^=regs[args[1]];z=int(not regs[args[0]])
  elif op=='add':v=regs[args[0]]+regs[args[1]];regs[args[0]]=v&255;carry=int(v>255)
  elif op in ('sbrc','sbrs'):
   bit=regs[args[0]]>>int(args[1])&1
   if bit==(0 if op=='sbrc' else 1):ip+=1;cycles+=1
  elif op=='brlo':
   if carry:ip=labels[arg[:-1]];cycles+=1;continue
  elif op in ('breq','brne','rjmp'):
   if op=='rjmp' or z==(1 if op=='breq' else 0):ip=labels[arg[:-1]];cycles+=1;continue
  elif op=='APU_WAIT_CYCLES':cycles+=int(arg)-1
  elif op=='nop':pass
  elif op=='subi':
   assert args[1]=='lo8(-(po_pcm))';v=regs[args[0]]-0;regs[args[0]]=v&255;carry=int(v<0)
  elif op=='sbci':assert args[1]=='hi8(-(po_pcm))';regs[args[0]]=2
  elif op=='ld':assert args==['ZH','Z'];regs['ZH']=11;cycles+=1
  else:raise AssertionError((op,arg))
  ip+=1
 return mem,regs,cycles
new=code(R/'src/2a03_inline.s');n=0
for mode in (0,1):
 for divider in (1,2,8,36):
  for seed in range(1,32768,337):
   mem=dict(ApuNoiseMode=mode,ApuNoiseDivider8=divider,ApuNoiseReload8=7,ApuNoiseLfsr=seed&255,ApuNoiseAmp=13);mem['ApuNoiseLfsr+1']=seed>>8
   b=run(*new,mem)
   expected=((seed>>1)|(((seed^(seed>>(6 if mode else 1)))&1)<<14)) if divider==1 else seed
   assert b[0]['ApuNoiseLfsr']==expected&255 and b[0]['ApuNoiseLfsr+1']==expected>>8
   assert b[1]['ZL']==128+(0 if expected&1 else 13) and b[2]==40,b
   n+=1
for index in range(76):
 for divider in range(1,9):
  mem=dict(ApuNoiseMode=128,po_pcm_read=index,po_pcm_div=divider)
  a=run(*new,mem);assert a[2]==40 and a[1]['ZL']==139,a
  assert a[0]['po_pcm_read']==((index+(divider==1))%76)
  assert a[0]['po_pcm_div']==(divider-1 if divider>1 else 8)
print('PASS',n,'unchanged noise cases and 608 PCM cases, all 40 cycles')
