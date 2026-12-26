"""Observe uninterrupted entrance music through a real controller-only handoff."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource
from test_triplet_loader import ControllerClient

ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);a=p.parse_args();base=a.base.resolve()
 out=base/'music-handoff';out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
 if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
 shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');cart=(base/'PUNCHOUT.UZE').read_bytes();_,s=load(base/'Playable.elf')
 movie=resource(cart,82);audio=int.from_bytes(movie[12:16],'little');cfg=out/'hardware.cfg'
 cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
 observations=[]
 with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled','--api-port','20042','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
  c=ControllerClient(20042,process)
  try:
   def get(name,n=1):return int.from_bytes(c.read(s[name],n),'little')
   def until(name):
    at=s[name]//2
    if c.cmd('READ_REGS')['pc']&32767==at:c.cmd('STEP_INTO')
    c.cmd(f'RUN_TO {at}');deadline=time.monotonic()+120
    while not c.cmd('GET_STATE')['paused']:assert time.monotonic()<deadline,name;time.sleep(.005)
    assert c.cmd('READ_REGS')['pc']&32767==at,name
   until('po_ui_started');until('po_ui_scene_loaded');c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');c.cmd('CLEAR_INPUT 0');c.run(4)
   for _ in range(2):
    c.cmd('SET_INPUT 0 8 8');until('po_ui_scene_loaded');c.cmd('CLEAR_INPUT 0');c.run(4)
   c.cmd('SET_INPUT 0 8 8');until('po_movie_started');c.cmd('CLEAR_INPUT 0')
   candidates=[name for name,at in s.items() if at>=0x800000 and name.startswith('base.') and get(name,4)==audio]
   assert len(candidates)==1;cbase=candidates[0]
   position=next(name for name,at in s.items() if at>=0x800000 and name.startswith('position.'))
   def observe(stage):
    item=dict(stage=stage,base=get(cbase,4),position=get(position,2),remaining=get('remaining'),track=get('po_audio_track'),pending=get('pending'),consumed=get('consumed'),state=list(c.read(s['state'],14)))
    observations.append(item);return item
   until('po_movie_fight_ready');before=observe('handoff')
   assert before['base']==audio and before['track']==0 and before['position']>10,('Player reset at handoff',before)
   for _ in range(20):
    until('po_crowd_frame_done');item=observe('fight')
    if item['base']==24576:break
   after=observations[-1];assert after['base']==24576 and after['position']>256 and after['track']==0,('Song restarted',after)
   assert all(any(v['state']) for v in observations)
  finally:c.close();process.terminate()
 report=dict(passed=True,ram_injection=False,observations=observations,cartridge_sha256=hashlib.sha256(cart).hexdigest(),elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest())
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
