"""Check combo return poses, durations and clock pauses against ROM $8319."""
from pathlib import Path
import json,subprocess
from screen_capture import prg,CPU
R=Path(__file__).resolve().parents[1];O=R/'build/combo-recovery';O.mkdir(parents=True,exist_ok=True)
s=(R/'src/playable_runtime.inc').read_text();a=s.index('    if(core.mac_vm.punch_connected');b=s.index('    if(core.round_flow.phase==',a);body=s[a:b]
constants='\n'.join(x for x in (R/'src/PunchOutCore.h').read_text().splitlines() if x.startswith('#define PO_MAC_'))
code='#include <stdio.h>\n#include <stdint.h>\n'+constants+'\nstruct {struct {int punch_connected;} mac_vm;int mac_action,mac_action_timer;} core;int PO_RamRead8(void *p,int a){return 128;}\nint main(void){core.mac_vm.punch_connected=1;for(int a=5;a<=8;a++)for(int t=1;t<=14;t++){core.mac_action=a;core.mac_action_timer=t;int po_mac=0;'+body+'putchar(po_mac);}return 0;}'
(O/'poses.c').write_text(code);subprocess.run(['C:/mingw32/bin/gcc.exe',str(O/'poses.c'),'-o',str(O/'poses.exe')],check=True)
actual=subprocess.check_output([str(O/'poses.exe')]);poses=[x['pose'] for x in json.loads((R/'default/playable/mac-animation.json').read_text())['poses']];checks=0
poses=[x[0] if isinstance(x,list) and len(x)==1 else x for x in poses]
for action,state,duration in ((5,10,10),(6,9,9),(7,12,14),(8,11,14)):
 m=bytearray(65536);m[0x8000:0xa000]=prg[11*8192:12*8192];m[0xa000:]=prg[13*8192:];m[0x50]=state|128;m[0xbc]=1;m[0x4a]=32;m[0x4b]=5;contact=None
 for tick in range(100):
  c=CPU(m);c.pc=0x8319;c.depth=1;c.push(0x6f);c.push(0xff)
  for _ in range(20000):
   if c.pc==0x7000:break
   c.step()
  else:raise AssertionError('ROM sequencer did not return')
  if m[0x58]&128 and contact is None:contact=tick;m[0x58]=3
  if contact is None:continue
  timer=duration-(tick-contact)
  if not timer:assert m[0x50]==129 or m[0x51]==131;break
  assert poses[actual[(action-5)*14+timer-1]]==m[0x61],(action,timer,m[0x61])
  assert m[0x301]==int(2<=timer<=(7 if action>=7 else 3)),(action,timer,m[0x301])
  checks+=1
report=dict(passed=True,rom_pose_and_clock_checks=checks,recovery_fields={'left_body':10,'right_body':9,'head':14})
(O/'validation.json').write_text(json.dumps(report,indent=2));print(report)
