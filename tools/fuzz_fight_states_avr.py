"""Replay a saved fresh, controlled-star or controlled-health case in the normal AVR cartridge.

Break at PO_Frame and its caller's return address. No diagnostic hooks or
invulnerability are added, and loading/rendering time consumes no inputs.
"""
import argparse,hashlib,json,os,re,subprocess,time
from pathlib import Path
from avr_tools import tool
from nes_fight_reference import NesFight
from fuzz_fight_states import PRIMARY,WATCH
from fuzz_fight_reactions import value

R=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--case',required=True,type=Path)
parser.add_argument('--frames',type=int,default=256)
parser.add_argument('--output',type=Path,help='Save a new report without replacing the earlier case validation')
parser.add_argument('--expect-match',action='store_true')
parser.add_argument('--defense-fields',action='store_true',help='Also compare defense bytes, script lock, held-direction latch and input history')
parser.add_argument('--tempo-fields',action='store_true',help='Compare opponent windup baseline, current delay, decrement and floor')
parser.add_argument('--reaction-fields',action='store_true',help='Compare Mac punch-extension hurt-pose offset')
parser.add_argument('--contact-fields',action='store_true',help='Compare opponent defenses, both script locks, and combo timer/count')
parser.add_argument('--uppercut-fields',action='store_true',help='Also compare the uppercut-response budget')
parser.add_argument('--opponent-recovery-fields',action='store_true',help='Compare fall handshakes, coordinates and opponent script lock')
parser.add_argument('--opponent-fall-art',action='store_true',help='Check resident opponent poses during a controlled knockdown')
parser.add_argument('--getup-art',action='store_true',help='Check Mac walk-in poses against the original recovery script')
parser.add_argument('--uppercut-art',action='store_true',help='Check the controlled full-evasion return pose and horizontal position on updates 45..81')
parser.add_argument('--evasion-defense',type=int,choices=(128,129,255),help='Controlled test only: replace the first uppercut contact defense in both machines')
parser.add_argument('--clock-fields',action='store_true',help='Compare timer control, fractional clock, and normalized remaining seconds')
parser.add_argument('--fatal-fields',action='store_true',help='Compare both script locks, fall handshakes, clock enable and exhaustion')
parser.add_argument('--exhaustion-fields',action='store_true',help='Compare recovery meter, refill mode, cap and punch enable')
args=parser.parse_args();case=json.loads(args.case.read_text());saved=args.case.resolve().parent
assert case['scenario'] in ('fresh','stars','one-health','one-opponent-health','trade-health') and not case['invincible'],'Only fresh, controlled-star or controlled-health mortal entry is supported'
entry=(saved/case['entry_file']).read_bytes();all_buttons=(saved/case['input_file']).read_bytes()
assert hashlib.sha256(entry).hexdigest()==case['entry_sha256']
assert hashlib.sha256(all_buttons).hexdigest()==case['input_sha256']
assert 0<args.frames<=len(all_buttons)
buttons=all_buttons[:args.frames]
os.environ.setdefault('PUNCHOUT_PROBE_DIR',str(R/'default/training-runtime'))
import playable_probe as p
budget=json.loads((p.O/'budget.json').read_text())
assert not budget.get('diagnostic_invincibility') and not budget.get('not_for_release')
assert hashlib.sha256((p.O/'PUNCHOUT.UZE').read_bytes()).hexdigest()==budget['cartridge_sha256']
assert hashlib.sha256((p.O/'Playable.elf').read_bytes()).hexdigest()==budget['elf_sha256']
name=next(n for n in p.symbols if n.startswith('PO_Frame.'))
disassembly=subprocess.check_output([tool('avr-objdump'),'-d',str(p.O/'Playable.elf')],text=True)
calls=re.findall(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)(?:r?call)\s+[^\n]*<'+re.escape(name)+r'>',disassembly,re.M)
assert len(calls)==1,('Ambiguous PO_Frame caller',calls)
boundaries={'begin':p.symbols[name],'end':int(calls[0][0],16)+len(calls[0][1].split())}
def until(boundary):
 p.cmd(f'RUN_TO {boundaries[boundary]//2}');end=time.monotonic()+120
 while time.monotonic()<end:
  if p.cmd('GET_STATE')['paused']:return
  time.sleep(.01)
 raise TimeoutError(boundary)
def put(a,data):
 if isinstance(data,int):data=bytes((data&255,))
 p.cmd(f'WRITE_MEM SRAM {a&4095} '+' '.join(map(str,data)))
def address(a):return p.symbols['core']+(a if a<256 else a-512 if 0x300<=a<0x400 else a-720)
def snapshot():
 packed=p.read(p.symbols['core'],816);raw=bytearray(2048)
 raw[:256]=packed[:256];raw[0x300:0x400]=packed[256:512];raw[0x4d0:0x600]=packed[512:]
 return bytes(raw)
nes=NesFight(case['match'],entry,invincible=False);rows=[];first=None;hits=0;last_hp=entry[0x391]
forced_contacts=[]
if args.evasion_defense is not None:
 from screen_capture import prg
 assert case['match'] in (0,1) and entry[0x348]==case['match'] and entry[0x342]==3
 assert buttons[:2]==bytes((16,16)) and not any(buttons[2:]) and len(buttons)>=82
 original_step=nes.cpu.step
 def step():
  if nes.cpu.pc==0x8259 and nes.m[0x8259:0x8260]==prg[7*8192+0x259:7*8192+0x260] and nes.m[0x74]&128:
   nes.m[0xb6]=args.evasion_defense;forced_contacts.append(nes.m.frame)
  original_step()
 nes.cpu.step=step
art_updates=0;art_catchup_skips=0;opponent_poses=set()
if args.uppercut_art:
 assert case['match'] in (0,1) and entry[0x348]==case['match'] and entry[0x342]==3
 assert buttons[:2]==bytes((16,16)) and not any(buttons[2:]) and len(buttons)>=82
 art_base=int(re.search(r'PO_MAC_STAR_MISS_BASE (\d+)',(p.O/'assets.h').read_text())[1])
fields=dict(PRIMARY)
if args.opponent_recovery_fields:fields.update(fall_handshake=(5,0xbb),opponent_xy=(0xb0,0xb1),opponent_lock=(0x91,))
if args.reaction_fields:fields.update(mac_reaction_offset=(0x59,))
if args.defense_fields:
 fields.update(script_lock=(0x51,),guard_mode=(0x6a,),held_direction_latch=(0x6b,),incoming_defenses=(0x76,0x77),
  dpad=(0xd2,0xd3),punch_polls=(0xd5,0xd7,0xd9))
if args.tempo_fields:fields.update(opponent_tempo=(0x580,0x581,0x582,0x583))
if args.contact_fields:fields.update(opponent_defenses=(0xb6,0xb7,0xb8,0xb9),contact_locks=(0x51,0x91),combo=(0x4a,0x4b))
if args.uppercut_fields:fields.update(uppercut_budget=(0x348,))
if args.clock_fields:fields.update(clock_control=(0x301,),clock_fraction=(0x306,0x307))
if args.fatal_fields:fields.update(locks=(0x51,0x91),fall_handshake=(5,0xbb),clock_enable=(0x300,),exhaustion=(0xbc,))
if args.exhaustion_fields:fields.update(exhaustion_meter=(0x328,0x329,0x32a),can_punch=(0xbc,))
if args.evasion_defense is not None:fields.update(opponent_defenses=(0xb6,0xb7,0xb8,0xb9),script_lock=(0x51,))
try:
 for command in ('PAUSE','WATCH CLEAR ALL','BREAK CLEAR ALL','SCANLINE_PROFILE DISABLE','EMU_SET frame_limiter 0'):p.cmd(command)
 p.cmd(f'LOAD_ROM WAIT {p.O/"PUNCHOUT.UZE"}');p.run(1200)
 assert p.var('po_scene')==14,p.state()
 put(p.symbols['po_opponent'],case['match']);p.cmd('SET_INPUT 0 4 4');until('begin')
 assert p.read(address(0x50),1)==b'\x81' and p.read(address(0x90),1)==b'\x81','Missed fight entry'
 initial_budget=p.read(address(0x348),1)[0]
 assert initial_budget==entry[0x5b2],('Incorrect production uppercut initialization',initial_budget,entry[0x5b2])
 core=p.symbols['core'];put(core+820,bytes((entry[0x1e],0)))
 for a in (0x19,0x42,0x43,0x306,0x307,0x323,0x324):put(address(a),entry[a])
 put(address(0x342),entry[0x342])
 if case['scenario']=='one-health':
  assert entry[0x391]==1
  for a in range(0x390,0x394):put(address(a),entry[a])
 if case['scenario']=='one-opponent-health':
  assert entry[0x398:0x39b]==bytes((1,1,1))
  for a in range(0x398,0x39b):put(address(a),entry[a])
 if case['scenario']=='trade-health':
  for a in (*range(0x390,0x394),*range(0x398,0x39b)):put(address(a),entry[a])
 if case['scenario'] in ('stars','trade-health'):put(address(0x348),entry[0x348])
 else:assert initial_budget==entry[0x348]
 put(address(0x321),entry[0x323]);put(address(0x322),entry[0x324])
 seconds=180-(entry[0x302]*60+entry[0x304]*10+entry[0x305])
 for a,v in ((0x302,seconds//60),(0x304,seconds%60//10),(0x305,seconds%10)):put(address(a),v)
 initial_sd_reads=p.var('po_sd_reads',2)
 previous=entry[0xd0]
 for tick,mask in enumerate(buttons,1):
  put(core+816,bytes((mask,previous,mask&~previous,previous&~mask)));previous=mask
  if args.evasion_defense is not None and tick==45:put(address(0xb6),args.evasion_defense)
  until('end');actual=snapshot();expected=nes.frame(mask)
  if expected[0x391]<last_hp:hits+=1
  last_hp=expected[0x391]
  differences={field:dict(nes=value(field,expected,aa),avr=value(field,actual,aa))
   for field,aa in fields.items() if value(field,actual,aa)!=value(field,expected,aa)}
  if args.clock_fields:
   seconds=lambda r:r[0x302]*60+r[0x304]*10+r[0x305]
   if seconds(actual)!=180-seconds(expected):differences['remaining_seconds']=dict(nes=180-seconds(expected),avr=seconds(actual))
  rows.append(dict(update=tick,input=mask,nes={f'{a:03x}':expected[a] for a in WATCH},
   avr={f'{a:03x}':actual[a] for a in WATCH}))
  if differences:first=dict(update=tick,fields=differences);break
  # A completed loss can leave gameplay permanently after this sample.
  # State-only tests need no next-update breakpoint after their final row.
  if tick==len(buttons) and not (args.opponent_fall_art or args.uppercut_art or args.getup_art):break
  # $9D16 writes the final $54 pose directly to $61; $70 retains
  # the last incremental walk pose ($53). Referee-only requests preserve it.
  native_walk=expected[0x61] if 72<=expected[0x61]<=84 else expected[0x70]
  check_getup=args.getup_art and 538<=tick<=711 and 72<=native_walk<=84
  check_opponent=args.opponent_fall_art and bool(expected[5])
  check_art=check_opponent or (args.uppercut_art and 45<=tick<=81) or check_getup
  if check_art:p.cmd(f'BREAK SET {p.symbols["po_crowd_frame_done"]//2}')
  until('begin')
  if check_art:
   rendered=p.cmd('READ_REGS')['pc']==p.symbols['po_crowd_frame_done']//2
   p.cmd(f'BREAK CLEAR {p.symbols["po_crowd_frame_done"]//2}')
   if rendered and check_opponent:
    pf=(p.O/f'PF{case["match"]:02}.DAT').read_bytes();expected_pose=pf[64+expected[0xa1]]
    assert expected_pose<pf[10] and p.var('po_pose')==expected_pose,(tick,'Opponent fall art',expected[0xa1],expected_pose,p.var('po_pose'))
    opponent_poses.add(expected_pose);art_updates+=1;until('begin')
   elif rendered:
    expected_pose=33+native_walk-72 if check_getup else art_base+82-tick
    expected_x=0 if check_getup else 176-expected[0x15]
    actual_pose=p.var('po_mac')
    # Composite 67 contains the referee plus Mac's standing-at-bottom pose 72.
    shown_pose=33 if check_getup and actual_pose==67 else actual_pose
    assert (shown_pose,p.var('po_mac_x'))==(expected_pose,expected_x&255),(tick,'Recovery art' if check_getup else 'Uppercut art',actual_pose,p.var('po_mac_x'),expected_pose,expected_x)
    if check_getup and expected_pose==33:
     commands=p.read(512+(202-81)*6,22*6);blank=p.symbols['po_mac_row_0']//2
     assert any(int.from_bytes(commands[i+3:i+5],'little')!=blank for i in range(0,len(commands),6)),(tick,'Standing Mac clipped away')
    art_updates+=1;until('begin')
   else:art_catchup_skips+=1 # Main's fixed-rate catch-up can run without position().
 if args.opponent_fall_art and first is None:
  assert art_updates and len(opponent_poses)>=2,('No animated opponent fall exercised',art_updates,opponent_poses)
  assert p.var('po_sd_reads',2)==initial_sd_reads,'SD read during opponent fall'
 if args.evasion_defense is not None:assert len(forced_contacts)==1,forced_contacts
 report=dict(passed=first is None,case=case['case'],updates=len(rows),first_difference=first,
  unseeded_initial_uppercut_budget=initial_budget,initialization_verified=True,
  incoming_damage_events=hits,production_damage_enabled=True,logical_update_input=True,compared_fields=list(fields),
  opponent_fall_poses=sorted(opponent_poses),
  opponent_fall_art_updates=art_updates if args.opponent_fall_art else 0,
  uppercut_art_updates=art_updates if args.uppercut_art else 0,
  getup_art_updates=art_updates if args.getup_art else 0,
  uppercut_art_catchup_skips=art_catchup_skips,
  controlled_evasion_defense=args.evasion_defense,
  normalized_clock_compared=args.clock_fields,
  entry_sha256=case['entry_sha256'],input_sha256=hashlib.sha256(buttons).hexdigest(),
  cartridge_sha256=budget['cartridge_sha256'],elf_sha256=budget['elf_sha256'],
  scope='Normal AVR cartridge versus original ROM; sampled gameplay fields, not full visual/audio equivalence.',recent_updates=rows[-32:])
 out=args.output or saved/('avr-'+case['case']+'.json')
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({k:v for k,v in report.items() if k!='recent_updates'},indent=2))
 if args.expect_match:assert report['passed'],first
finally:
 for command in ('PAUSE','WATCH CLEAR ALL','BREAK CLEAR ALL','SCANLINE_PROFILE DISABLE','EMU_SET frame_limiter 1'):p.cmd(command)
