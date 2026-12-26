"""Observe real controller dodge/duck inputs in the packaged campaign."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_hardware import Client
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True)
 p.add_argument('--match',type=int,default=0)
 p.add_argument('--plan',choices=('all','roll','roll-near','combat-none','combat-left','combat-down-left','combat-right','combat-down-right','combat-duck','combat-roll-left','combat-roll-right'),default='all')
 a=p.parse_args();base=a.base.resolve()
 out=base/f'dodge-inputs-m{a.match:02}-{a.plan}';out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
 if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
 shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');_,s=load(base/'Playable.elf')
 cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
 plans=[('left',[(64,10),(0,45)]),('right',[(128,10),(0,45)]),('down-left',[(96,10),(0,45)]),('down-right',[(160,10),(0,45)]),('double-down',[(32,3),(0,4),(32,3),(0,45)])]
 if a.plan in ('roll','roll-near'):
  delay=3 if a.plan=='roll-near' else 8
  plans=[('down-to-down-left',[(32,delay),(96,12),(0,40)]),('down-to-down-right',[(32,delay),(160,12),(0,40)]),('left-to-down-left',[(64,delay),(96,12),(0,40)]),('right-to-down-right',[(128,delay),(160,12),(0,40)])]
 elif a.plan.startswith('combat-'):
  direction={'combat-none':0,'combat-left':64,'combat-down-left':96,'combat-right':128,'combat-down-right':160}
  if a.plan=='combat-duck':parts=[(0,78),(32,3),(0,4),(32,5),(0,60)]
  elif a.plan.startswith('combat-roll-'):parts=[(0,78),(32,3),(96 if a.plan.endswith('left') else 160,34),(0,35)]
  else:parts=[(0,78),(direction[a.plan],37),(0,35)]
  plans=[(a.plan,parts)]
 with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled','--api-port','20045','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
  c=Client(20045,proc)
  try:
   def until(n):
    at=s[n]//2
    if c.cmd('READ_REGS')['pc']&32767==at:c.cmd('STEP_INTO')
    c.cmd(f'RUN_TO {at}');deadline=time.monotonic()+120
    while not c.cmd('GET_STATE')['paused']:
     assert time.monotonic()<deadline,n;time.sleep(.005)
    assert c.cmd('READ_REGS')['pc']&32767==at,n
   until('po_ui_started');until('po_ui_scene_loaded');c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');c.cmd('CLEAR_INPUT 0');c.run(4)
   for _ in range(a.match):c.cmd('SET_INPUT 0 128 8');c.run(8);c.cmd('CLEAR_INPUT 0');c.run(4)
   c.cmd('SET_INPUT 0 4 8');until('po_ui_fight_loaded');c.cmd('CLEAR_INPUT 0');until('po_crowd_frame_done')
   marker=s['po_crowd_frame_done']//2;c.cmd('LOGICAL CLEAR');c.cmd(f'LOGICAL CONFIG {marker} {marker} 1 30000000 0')
   c.cmd(f'LOGICAL RANGE SRAM {s["core"]&4095} 256')
   for n,size in (('po_action',1),('po_mac',1),('po_mac_x',1),('po_mac_y',1),('po_health',1),('po_ticks',2),('po_epoch',1)):
    c.cmd(f'LOGICAL RANGE SRAM {s[n]&4095} {size}')
   for _,parts in plans:
    for mask,count in parts:c.cmd(f'LOGICAL INPUT {mask} {count}')
   c.cmd('LOGICAL START 0');c.cmd('RESUME');deadline=time.monotonic()+180
   while not c.cmd('GET_STATE')['paused']:
    assert time.monotonic()<deadline;time.sleep(.02)
   status=c.cmd('LOGICAL STATUS');capacity=c.cmd('MEM_SIZE SPIRAM')['size'];c.cmd('LOGICAL STOP');trace=out/'trace.jsonl';trace.unlink(missing_ok=True);c.cmd(f'LOGICAL EXPORT {trace}')
  finally:c.close();proc.terminate()
 rows=[json.loads(v) for v in trace.read_text().splitlines()][1:];at=0;cases=[]
 epochs=[bytes.fromhex(v['hex'])[263] for v in rows];pacing=[(b-a)&255 for a,b in zip(epochs,epochs[1:])]
 for name,parts in plans:
  count=sum(n for _,n in parts);events=[];previous=None
  for row in rows[at:at+count]:
   b=bytes.fromhex(row['hex']);state=(b[256],b[257],b[258],b[259],b[260],b[0x50],b[0x76],b[0x98],b[0xd2],b[0xd3])
   if state!=previous:events.append(dict(update=row['update'],tick=int.from_bytes(b[261:263],'little'),health=b[260],action=b[256],pose=b[257],x=int.from_bytes(b[258:259],'little',signed=True),y=int.from_bytes(b[259:260],'little',signed=True),script=b[0x50],defense=b[0x76],contact=b[0x98],dpad=b[0xd2],history=b[0xd3]));previous=state
  cases.append(dict(name=name,inputs=parts,events=events));at+=count
 report=dict(status=status,capacity=capacity,cases=cases,publication_pacing=pacing,ram_injection=False,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest(),elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest())
 (out/'observation.json').write_text(json.dumps(report,indent=2)+'\n')
 for v in cases:print(v['name'],[(e['update'],e['action'],e['pose'],e['defense']) for e in v['events']])
if __name__=='__main__':main()
