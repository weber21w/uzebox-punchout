"""Trace actual 128K tired recovery using a zero-heart core checkpoint."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_hardware import Client

ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--match',type=int,default=0)
 a=p.parse_args();base=a.base.resolve();out=base/f'exhaustion-m{a.match:02}';out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
 if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
 shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');_,s=load(base/'Playable.elf')
 cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
 with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled','--api-port','20040','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
  c=Client(20040,process)
  try:
   def get(n,size=1):return int.from_bytes(c.read(s[n],size),'little')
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
   initial=b''.join(c.read(s['core']+i,min(128,1172-i)) for i in range(0,1172,128));(out/'initial-core.bin').write_bytes(initial)
   # Native last-heart-loss state. No SPI assets or code are injected.
   for offset,data in ((0x121,bytes(4)),(0x128,bytes((32,0,initial[0x2d4]))),(0xbc,b'\0'),(0x36,bytes(((initial[0x36]&128)|4,128)))):
    c.write('SRAM',(s['core']+offset)&4095,data)
   marker=s['po_crowd_frame_done']//2;c.cmd('LOGICAL CLEAR');c.cmd(f'LOGICAL CONFIG {marker} {marker} 1 30000000 0')
   c.cmd(f'LOGICAL RANGE SRAM {s["core"]&4095} 256');c.cmd(f'LOGICAL RANGE SRAM {(s["core"]+0x120)&4095} 18')
   c.cmd(f'LOGICAL RANGE SRAM {(s["core"]+0x2d0)&4095} 10');c.cmd(f'LOGICAL RANGE SRAM {s["po_ticks"]&4095} 2')
   for _ in range(60):c.cmd('LOGICAL INPUT 64 20');c.cmd('LOGICAL INPUT 0 20')
   c.cmd('LOGICAL START 0');c.cmd('RESUME');deadline=time.monotonic()+180
   while not c.cmd('GET_STATE')['paused']:
    assert time.monotonic()<deadline;time.sleep(.02)
   status=c.cmd('LOGICAL STATUS');c.cmd('LOGICAL STOP');trace=out/'trace.jsonl';trace.unlink(missing_ok=True);c.cmd(f'LOGICAL EXPORT {trace}')
  finally:c.close();process.terminate()
 records=[json.loads(line) for line in trace.read_text().splitlines()][1:];events=[];previous=None
 for row in records:
  b=bytes.fromhex(row['hex']);tick=int.from_bytes(b[-2:],'little');key=(b[0xbc],b[0x50],b[0x76],b[0x128-0x120+256],tuple(b[257:261]))
  if key!=previous:
   events.append(dict(tick=tick,exhaustion=b[0xbc],mac_script=b[0x50],defense=b[0x76],meter=b[264],hearts=list(b[257:261]),opponent_state=b[0x90],contact=b[0x98],profile=list(b[274:284])))
   previous=key
 recovered=any(v['exhaustion'] and (v['hearts'][2] or v['hearts'][3]) for v in events)
 report=dict(passed=recovered,status=status,events=events,recovered=recovered,core_checkpoint_injected=True,
  spi_ram_injection=False,cartridge_sha256=hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest(),
  elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest())
 (out/'observation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
 assert recovered,'Recovery failed to refill hearts'
if __name__=='__main__':main()
