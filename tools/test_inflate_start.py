"""Execute linked inflater initialization and verify every SRAM byte and ABI."""
from pathlib import Path
import os,random,json,hashlib
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
program,symbols=load(O/'Playable.elf');at={k:symbols[k]&65535 for k in ('po_lines','po_anim','po_anim_start','po_anim_index','po_anim_ahead','po_scene_bank')}
rng=random.Random(0x15a);cases=0;cycles=[]
for source in (0,255,256,32768,65535):
 for history in (0,1280,16384,32768,49152,65535):
  for window in (0,2048,8192,16384):
   for bank in (0,2):
    memory=bytearray(rng.randbytes(4096));memory[at['po_scene_bank']]=bank;expected=memory[:]
    def put(name,value,size):expected[at[name]:at[name]+size]=value.to_bytes(size,'little')
    put('po_anim',source+((bank if window else 1)<<16),3);put('po_anim_start',history,2)
    put('po_anim_index',0,1);put('po_anim_ahead',0 if window else 2,1)
    state=at['po_lines']+256
    for off,data in ((1,b'\0'),(3,b'\0\0'),(7,history.to_bytes(2,'little')),(9,window.to_bytes(2,'little')),
                     (11,history.to_bytes(2,'little')),(13,bytes((bank+1 if window else 0,))),(18,b'\0\0')):
     expected[state+off:state+off+len(data)]=data
    _,n,*_=run(program,symbols['inflate_start'],memory,0,0,0,0,
      registers={24:source&255,25:source>>8,22:history&255,23:history>>8,20:window&255,21:window>>8})
    assert memory==expected,(source,history,window,bank)
    cycles.append(n);cases+=1
payload_cases=0
for bank in (0,1,2,3):
 for source in (0,255,32768,65535):
  for count in (0,1,128,255):
   memory=bytearray(rng.randbytes(4096));memory[at['po_scene_bank']]=bank;before=memory[:];regs={}
   destination=0x720
   run(program,symbols['scene_payload'],memory,0,0,0,0,
    registers={24:source&255,25:source>>8,22:destination&255,23:destination>>8,20:count},
    stop_pc=symbols['scene_read'],registers_out=regs)
   assert memory==before
   assert sum(regs[22+j]<<(8*j) for j in range(4))==source+((bank&2)<<16)
   assert regs[20]+256*regs[21]==destination and regs[18]+256*regs[19]==count
   payload_cases+=1
report=dict(passed=True,cases=cases,payload_cases=payload_cases,exact_sram_bounds=True,abi_preserved=True,cycles=[min(cycles),max(cycles)],
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'inflate-start-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
