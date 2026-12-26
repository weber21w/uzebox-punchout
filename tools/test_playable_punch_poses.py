"""Compare playable normal-punch lead-ins with the original ROM sequencer."""
from pathlib import Path
import json,re,subprocess
from mini6502 import CPU
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
source=(R/'src/playable_runtime.inc').read_text()
cases=source[source.index('    case PO_MAC_LEFT_BODY:'):source.index('    case PO_MAC_STAR_PUNCH:')]
constants='\n'.join(l for l in (R/'src/PunchOutCore.h').read_text().splitlines() if l.startswith('#define PO_MAC_'))
code='#include <stdio.h>\n'+constants+'\nstruct {unsigned char mac_action_timer;} core;\nint main(void){for(int action=5;action<=8;++action)for(int t=0;t<=26;++t){core.mac_action_timer=t;unsigned char po_mac=0;switch(action){'+cases+'}putchar(po_mac);}return 0;}\n'
p=O/'host-test/punch-poses.c';p.write_text(code);exe=p.with_suffix('.exe')
subprocess.run(['C:/mingw32/bin/gcc.exe',str(p),'-o',str(exe)],check=True);actual=subprocess.check_output([str(exe)])
poses=[v['pose'] for v in json.loads((O/'mac-animation.json').read_text())['poses']]
prg=(R/'assets/punchout.nes').read_bytes()[16:131088];checks=0
for action,state,duration,contact in ((5,10,21,9),(6,9,23,11),(7,12,22,10),(8,11,22,10)):
 m=bytearray(65536);m[0x8000:0xa000]=prg[11*8192:12*8192];m[0xa000:]=prg[13*8192:];m[0x50]=state|128;m[0xbc]=1
 expected=[]
 for tick in range(contact+1):
  c=CPU(m);c.pc=0x8319;c.depth=1;c.push(0x6f);c.push(0xff)
  for _ in range(20000):
   if c.pc==0x7000:break
   assert c.step()
  else:raise AssertionError('ROM did not return')
  expected.append(m[0x61])
 for comp in range(10):
  for tick in range(max(0,contact-comp)+1):
   got=poses[actual[(action-5)*27+duration-comp-tick]]
   assert got==expected[comp+tick],(action,comp,tick,got,expected[comp+tick]);checks+=1
 assert poses[actual[(action-5)*27+1]]=={5:17,6:22,7:26,8:32}[action]
report=dict(passed=True,rom_windup_checks=checks,lag_comp_values=10,scope='Normal-punch lead-in through contact and hand-correct first recovery pose; existing shortened action duration retained.')
(O/'punch-animation-validation.json').write_text(json.dumps(report,indent=2));print(report)
