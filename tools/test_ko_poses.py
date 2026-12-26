"""Replay the TAS through the compiled playable pose selector, not a copy of its timing."""
from pathlib import Path
import json,subprocess,re,sys
from test_live_fight_graphics_bridge import write_stubs
R=Path(__file__).resolve().parents[1];O=R/'default/playable/ko-pose-tests';O.mkdir(exist_ok=True)
if not (O/'avr').exists():write_stubs(O)
C=R/'build/tas-bk2-entry-comparison';report=json.loads((C/'comparison.json').read_text())
if report['comparisons']['rng_aligned']['ticks_compared']<2040:
 subprocess.run([sys.executable,'-B',str(R/'tools/compare_tas_first_bout.py'),'--entry-ready','--ticks','2040'],check=True,stdout=subprocess.DEVNULL)
 report=json.loads((C/'comparison.json').read_text())
s=(R/'src/playable_runtime.inc').read_text();arrays=s[s.index('static const uint8_t po_mac_fall'):s.index('volatile uint8_t po_mac_color')]
selector=s[s.index('    po_mac_x=0;'):s.index('    /* ROM windup poses lead into contact;')]
selector=selector.replace('core','c').replace('frame.','f.')
visual='static uint8_t po_mac;\n'+arrays+'\nstatic unsigned visual(void){uint8_t previous_mac=po_mac,tired=0;int po_mac_x,po_mac_y;unsigned po_ticks=c.fight_frame;\n'+selector+'\nreturn po_mac;}\n'
source='#include <avr/pgmspace.h>\n'+(C/'replay.c').read_text();source=source.replace('int main(',visual+'\nint main(',1).replace('fwrite(c.ram,1,2048,stdout);','printf("%u %u %u\\n",visual(),PO_RamRead8(&c,0xf0),c.round_flow.phase);')
source=source.replace('PO_SetInput(&c,b);','PO_RamWrite8(&c,0xf0,0);PO_SetInput(&c,b);')
(O/'test.c').write_text(source)
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
exe=O/'test.exe';subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'test.c'),'-o',str(exe)],check=True)
n=(R/'build/fidelity-reference/tas-bk2/ram.bin').read_bytes();start=report['alignment']['nes_first_fight_trace_row'];initial=n[start*2048:(start+1)*2048]
args=[str(initial[a]) for a in (0x1e,0x19,0xd0)]
values=list(map(int,subprocess.check_output([str(exe),*args],input=(C/'inputs.bin').read_bytes()[:2040]).split()))
actual=values[::3];sounds=values[1::3];phases=values[2::3]
assert phases[2038]==5 and phases[2039]==4
assert n[(start+2039)*2048]==1 and n[(start+2040)*2048]==254
for tick in [1186+39*i for i in range(10)]:assert sounds[tick-1]==16,(tick,sounds[tick-1])
assert sounds[1632]==14 and sounds[1696]==21
poses=json.loads((R/'default/playable/mac-animation.json').read_text())['poses'];assert poses[97]['pose']==88
for tick in list(range(855,1131))+list(range(1659,2040)):
 pose=poses[actual[tick-1]]['pose'];pose=pose[-1] if isinstance(pose,list) else pose
 assert pose==n[(start+tick)*2048+0x61],(tick,pose,n[(start+tick)*2048+0x61])
result=dict(passed=True,first_tick=855,last_tick=2039,pose_updates=657,results_transition_tick=2040,scope='Compiled runtime selector: uppercut windup, fatal recovery, retreat/referee entrance and Mac victory against native TAS pose IDs; count/KO/crowd timing verified; intermediate referee gestures reuse existing art')
(O/'validation.json').write_text(json.dumps(result,indent=2));print(result)


