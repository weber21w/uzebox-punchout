"""Exercise linked sector loaders with modeled SD/SPI transfers and failures."""
import argparse,hashlib,json,os,random,struct,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
from pose_avr_test_cpu import load,run
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime')))
parser.add_argument('--baseline',type=Path)
args=parser.parse_args()
folders=([args.baseline] if args.baseline else [])+[args.output]
rng=random.Random(915)

class CardFailure(Exception):pass

def data(sector):return bytes((sector*7+i*29+(i>>8)*31)&255 for i in range(512))

reports=[]
for O in folders:
 folder=str(O);program,symbols=load(O/'Playable.elf');flash=(O/'Playable.bin').read_bytes()
 # The tiny interpreter has a separate logical push stack, rather than a
 # memory-backed SP. Model GCC's shared, zero-local-byte epilogue with the
 # equivalent pops; transfers and all loop/error instructions remain linked.
 entry=symbols['resource_load'];pushed=[];pc=entry
 while program[pc][0]=='push':pushed.append(program[pc][1][0]);pc+=2
 exits=[a for a in range(entry,entry+200,2) if a in program and program[a][0]=='in' and program[a][1]==['r28','0x3d']]
 if exits:
  assert len(exits)==1 and program[exits[0]+4][0]=='ldi' and program[exits[0]+6][0]=='jmp'
  program=dict(program);program[exits[0]]=('rjmp',[],2,0x100000)
  for i,register in enumerate(reversed(pushed)):program[0x100000+i*2]=('pop',[register],2,None)
  program[0x100000+len(pushed)*2]=('ret',[],2,None)
 storage=symbols['po_storage']&65535;reads=symbols['po_sd_reads']&65535;cases=[]
 for offset in (0,512,32768,65024,65536,130560,131072,196608):
  for count in (0,1,2,3,127,128,129,256,384,512):
   failures=[None]+[(kind,which) for kind in ('next','read') for which in sorted({1,2,count-1}) if 0<which<count]
   for failure in failures:
    memory=bytearray(rng.randbytes(4096));memory[storage:storage+512]=data(0)
    memory[reads:reads+2]=(65534).to_bytes(2,'little');before=memory[:]
    state=dict(cursor=0,next=0,read=0,written=0,failed=False)
    def clobber(regs,result):
     for no in (*range(18,28),30,31):regs[no]=(no*17+state['written'])&255
     regs[24]=result;regs[1]=0
    def next_sector(regs,ram):
     state['next']+=1
     bad=failure==('next',state['next'])
     if not bad:state['cursor']+=1
     clobber(regs,int(bad))
    def read_sector(regs,ram):
     state['read']+=1
     bad=failure==('read',state['read'])
     if not bad:ram[storage:storage+512]=data(state['cursor'])
     clobber(regs,int(bad))
    def write_spi(regs,ram):
     target=(regs[24]<<16)|regs[22]|regs[23]<<8
     source=regs[20]|regs[21]<<8;size=regs[18]|regs[19]<<8
     assert (target,source,size)==(offset+512*state['written'],storage,512),(folder,offset,count,failure,'transfer')
     assert ram[source:source+size]==data(state['written'])
     state['written']+=1;clobber(regs,0)
    def fail(regs,ram):
     assert failure and regs[24]==(5 if failure[0]=='next' else 4),(folder,failure,'error code')
     state['failed']=True;raise CardFailure
    length=count*512
    args={22:length&255,23:length>>8&255,24:length>>16&255,25:0,
          18:offset&255,19:offset>>8&255,20:offset>>16&255,21:0}
    try:
     _,cycles,*_=run(program,symbols['resource_load'],memory,0,0,0,0,registers=args,flash=flash,
       call_hooks={symbols['FS_Next_Sector']:next_sector,symbols['FS_Read_Sector']:read_sector,
                   symbols['SpiRamWriteFrom']:write_spi,symbols['fail']:fail})
    except CardFailure:
     cycles=None
    assert state['failed']==bool(failure)
    assert state['written']==(failure[1] if failure else count),(folder,failure,state)
    successes=(failure[1]-1 if failure else max(0,count-1))
    expected=before[:]
    expected[storage:storage+512]=data(successes)
    expected[reads:reads+2]=((65534+successes)&65535).to_bytes(2,'little')
    assert memory==expected,(folder,offset,count,failure,'RAM')
    cases.append(dict(offset=offset,sectors=count,failure=failure,cycles=cycles))
 # Prove all resource_load inputs used by this cartridge meet its alignment contract.
 rom=(O/'PUNCHOUT.UZE').read_bytes();aligned=0
 for resource in range(114):
  sector,count=struct.unpack_from('<HH',rom,61952+8+resource*4)
  if not count:continue
  raw=rom[sector*512:(sector+count)*512]
  assert len(raw)==count*512
  size=struct.unpack_from('<I',raw,4)[0]
  assert size and size%512==0 and size<=131072,(resource,size)
  if raw[:4]==b'PCR1':assert (262144-size)%512==0
  else:assert raw[:4] in (b'PFA4',b'PSC2')
  aligned+=1
  if 53<=resource<81:
   skip=struct.unpack_from('<H',raw,288)[0]*512
   assert skip==size and raw[skip:skip+4]==b'PSC2'
   appended=struct.unpack_from('<I',raw,skip+4)[0]
   assert appended%512==0 and appended<=262144 and skip+appended==len(raw)
   assert raw[skip+260:skip+264] in (b'DBR2',b'DBR3',b'DBR4')
 reports.append(dict(folder=folder,passed=True,cases=len(cases),aligned_resources=aligned,
   cycles_128_sectors=next(c['cycles'] for c in cases if c['offset']==32768 and c['sectors']==128 and not c['failure']),
   elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()))
report=dict(passed=True,scope='Linked AVR loader bodies; SD/SPI hardware and GCC shared stack epilogue modeled. Caller-clobbered registers poisoned. Sector-aligned inputs only.',results=reports)
report.update(elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'resource-loader-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
