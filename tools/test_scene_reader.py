"""Check linked AVR stream readers, including cache rollover and epoch retries."""
import argparse,hashlib,json,os,random,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
from pose_avr_test_cpu import load,run
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime')))
parser.add_argument('--baseline',type=Path)
args=parser.parse_args()
folders=([args.baseline] if args.baseline else [])+[args.output]
rng=random.Random(1138)

def payload(address,n):
    return bytes(((a*37+(a>>8)*13+(a>>16)*17)&255) for a in range(address,address+n))

reports=[]
for O in folders:
    folder=str(O);program,symbols=load(O/'Playable.elf');flash=(O/'Playable.bin').read_bytes()
    at={name:symbols[name]&65535 for name in ('po_anim','po_anim_index','po_anim_ahead','po_storage','po_epoch')}
    cycles_by_path={};cases=0
    for address in (0,0x7f00,0xff00,0xfff9,0x1ff80,0x20000,0x3ff00,0xffff00):
      for ahead in (0,1,2):
       for index in (0,1,127,255):
        for retries in (0,1,3):
         mem=bytearray(rng.randbytes(4096));mem[at['po_epoch']]=254
         mem[at['po_anim']:at['po_anim']+3]=address.to_bytes(3,'little')
         mem[at['po_anim_index']]=index;mem[at['po_anim_ahead']]=ahead
         expected=mem[:];calls=[]
         if not index:
          if ahead==1:
           expected[at['po_storage']:at['po_storage']+256]=mem[at['po_storage']+256:at['po_storage']+512]
          n=512 if ahead==2 else 256
          target=at['po_storage']+(256 if ahead==1 else 0)
          expected[target:target+n]=payload(address,n)
          expected[at['po_anim']:at['po_anim']+3]=((address+n)&0xffffff).to_bytes(3,'little')
          expected[at['po_anim_ahead']]=min(ahead,1)
          expected[at['po_epoch']]=(254+retries)&255
         expected[at['po_anim_index']]=(index+1)&255
         value=expected[at['po_storage']+index]
         def read_into(regs,ram):
          source=regs[24]*65536+regs[22]+256*regs[23]
          destination=regs[20]+256*regs[21];length=regs[18]+256*regs[19]
          assert (source,destination,length)==(address,target,n)
          calls.append((source,destination,length))
          if len(calls)<=retries:
           ram[destination:destination+length]=bytes([0xa5])*length
           ram[at['po_epoch']]=(ram[at['po_epoch']]+1)&255
          else:ram[destination:destination+length]=payload(source,length)
          # Kernel ABI: r0, Z, and r20..r23 are preserved.
          regs[18]=regs[19]=0;regs[24]=0x57;regs[25]=0xff
          regs[26]=(destination+length)&255;regs[27]=(destination+length)>>8
         result,cycles,*_=run(program,symbols['anim_raw'],mem,0,0,0,at['po_epoch'],
           flash=flash,call_hooks={symbols['SpiRamReadInto']:read_into})
         assert result==value,(folder,address,ahead,index,retries,'return')
         assert mem==expected,(folder,address,ahead,index,retries,'memory')
         assert len(calls)==(retries+1 if not index else 0)
         if not retries:cycles_by_path.setdefault(f'index{index}-ahead{ahead}',[]).append(cycles)
         cases+=1
    reports.append(dict(folder=folder,passed=True,cases=cases,
        cycles={k:[min(v),max(v)] for k,v in cycles_by_path.items()},
        elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()))
report=dict(passed=True,scope='Linked AVR stream readers and real retry wrapper; SPI hardware modeled.',results=reports)
report.update(elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'scene-reader-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
