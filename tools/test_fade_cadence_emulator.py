"""Observe fade completion at its exact AVR PC, not at frame-poll boundaries.

Accepts the same --cartridge and --elf options as the transition fixture.
"""
from pathlib import Path
import hashlib,time
R=Path(__file__).resolve().parents[1]
# Reuse exactly the transition test's startup, symbols and forced victory.
source=(R/'tools/test_postbout_transitions_emulator.py').read_text()
exec(compile(source[:source.index('seen=[];')],str(R/'tools/test_postbout_transitions_emulator.py'),'exec'))
from pose_avr_test_cpu import load
program,linked=load(args.elf)
start=linked['fade_out'];end=next(a for a in sorted(linked.values()) if a>start)
calls=[a for a in sorted(program) if start<=a<end and program[a][0]=='call' and program[a][3]==linked['fade_span']]
assert len(calls)==7,calls
target=(calls[-1]+4)//2  # API program addresses are AVR words.
colors=read(symbols['po_mac_fade'],4);lut=fade_data();samples=[]
try:
 for limit in (48,32,16,0):
  colors=bytes(lut[256+(lut[v]-16 if lut[v]>=16 else 15)] if lut[v]>=limit else v for v in colors)
  cmd(f'RUN_TO {target}')
  deadline=time.monotonic()+45
  while time.monotonic()<deadline:
   state_now=cmd('GET_STATE')
   if state_now['paused']:break
   time.sleep(.01)
  else:raise RuntimeError('Fade completion breakpoint was not reached')
  actual=read(symbols['po_mac_fade'],4);assert actual==colors,(limit,actual,colors)
  samples.append(dict(limit=limit,frame=state_now['frame'],vsync=var('vsync_counter',2),clock=var('po_transition_clock'),colors=list(actual)))
  cmd('STEP_INTO')  # Leave this PC before running to its next occurrence.
 intervals=[(b['vsync']-a['vsync'])&65535 for a,b in zip(samples,samples[1:])]
 clocks=[(b['clock']-a['clock'])&255 for a,b in zip(samples,samples[1:])]
 assert intervals==[8,8,8] and clocks==[8,8,8],samples
 report=dict(passed=True,linked_elf_sha256=hashlib.sha256(args.elf.read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256(args.cartridge.read_bytes()).hexdigest(),
     completion_pc_word=target,samples=samples,vsync_intervals=intervals,clock_intervals=clocks,
     scope='Forced victory fixture; CPU paused immediately after the final Mac palette fade call at each level.')
 (args.elf.parent/'fade-cadence-validation.json').write_text(json.dumps(report,indent=2));print(report)
finally:
 cmd('BREAK TEMP CLEAR');cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
