"""Replay a fuzz case through the real diagnostic AVR cartridge via API.

Breaks at logical PO_Frame boundaries, so rendering and SD stalls never
consume an attack input. The cartridge itself suppresses incoming hits.
"""
import argparse,hashlib,json,os,time
from pathlib import Path
R=Path(__file__).resolve().parents[1]
os.environ.setdefault('PUNCHOUT_PROBE_DIR',str(R/'default/attack-fuzz-playable'))
import playable_probe as p
from nes_fight_reference import NesFight,capture
from fuzz_fight_reactions import FIELDS,DETAIL,stream,value

def put(address,data):
    if isinstance(data,int):data=bytes((data&255,))
    p.cmd(f'WRITE_MEM SRAM {address&4095} '+' '.join(map(str,data)))
def until(label,timeout=120):
    p.cmd(f'RUN_TO {p.symbols[label]//2}');end=time.monotonic()+timeout
    while time.monotonic()<end:
        if p.cmd('GET_STATE')['paused']:return
        time.sleep(.01)
    raise TimeoutError(label)
def address(a):
    return p.symbols['core']+(a if a<256 else a-512 if 0x300<=a<0x400 else a-720)
def snapshot():
    packed=p.read(p.symbols['core'],816);raw=bytearray(2048)
    raw[:256]=packed[:256];raw[0x300:0x400]=packed[256:512];raw[0x4d0:0x600]=packed[512:]
    return raw

parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--match',type=int,default=0);parser.add_argument('--seed',type=lambda x:int(x,0),default=0x504f0000);parser.add_argument('--frames',type=int,default=194);parser.add_argument('--input',type=Path);parser.add_argument('--idle',action='store_true');parser.add_argument('--safety-only',action='store_true');args=parser.parse_args()
budget=json.loads((p.O/'budget.json').read_text());assert budget.get('diagnostic_invincibility') and budget.get('not_for_release')
buttons=args.input.read_bytes() if args.input else bytes(args.frames) if args.idle else stream(args.seed,args.frames)
entry=capture(args.match)['handoff_ram'];nes=NesFight(args.match,entry,invincible=True)
rows=[];differences=None;previous=entry[0xd0]
try:
    p.cmd('PAUSE');p.cmd('WATCH CLEAR ALL');p.cmd('BREAK CLEAR ALL');p.cmd('EMU_SET frame_limiter 0')
    p.cmd(f'LOAD_ROM WAIT {p.O/"PUNCHOUT.UZE"}');p.run(1200)
    assert p.var('po_scene')==14,p.state()
    put(p.symbols['po_opponent'],args.match);p.cmd('SET_INPUT 0 4 4');until('po_fuzz_frame_begin')
    assert p.read(address(0x50),1)==b'\x81' and p.read(address(0x90),1)==b'\x81','Replay missed the fight-entry boundary'
    core=p.symbols['core'];put(core+820,bytes((entry[0x1e],0)))
    for a in (0x19,0x42,0x43,0x306,0x307,0x323,0x324):put(address(a),entry[a])
    # Match the host harness's SetMacHearts entry alignment. The AVR HUD
    # retains a queued target as well as current digits, including bouts
    # whose NES handoff begins with fewer than twenty hearts.
    put(address(0x321),entry[0x323]);put(address(0x322),entry[0x324])
    seconds=180-(entry[0x302]*60+entry[0x304]*10+entry[0x305])
    for a,v in ((0x302,seconds//60),(0x304,seconds%60//10),(0x305,seconds%10)):put(address(a),v)
    for tick,mask in enumerate(buttons,1):
        # Packed core input fields precede fight_frame; validated by the
        # generated header's unchanged 816-byte RAM allocation.
        put(core+816,bytes((mask,previous,mask&~previous,previous&~mask)));previous=mask
        until('po_fuzz_frame_end');actual=snapshot();expected=nes.frame(mask)
        assert actual[0x391]==96 and expected[0x391]==96,('invincibility failed',tick)
        assert (actual[0x50]&127) not in (16,67),('Mac reacted to a hit',tick)
        diff={name:{'nes':value(name,expected,aa),'avr':value(name,actual,aa)} for name,aa in FIELDS.items() if value(name,actual,aa)!=value(name,expected,aa)}
        rows.append(dict(tick=tick,input=mask,nes={hex(a):expected[a] for a in DETAIL},avr={hex(a):actual[a] for a in DETAIL}))
        if diff:
            if differences is None:differences=dict(tick=tick,fields=diff)
            if not args.safety_only:break
        until('po_fuzz_frame_begin')
    suppressed=p.var('po_fuzz_suppressed',2) if 'po_fuzz_suppressed' in p.symbols else None
    if args.safety_only:assert suppressed and nes.incoming_suppressed,('No incoming contacts exercised',suppressed,nes.incoming_suppressed)
    report=dict(passed=differences is None or args.safety_only,match=args.match,seed=args.seed,updates=len(rows),
        scope='Invulnerability only; state mismatches are retained' if args.safety_only else 'Differential combat replay',
        first_difference=differences,recent_updates=rows[-32:],test_only_invincibility=True,
        incoming_hits_suppressed=nes.incoming_suppressed,avr_incoming_hits_suppressed=suppressed,logical_update_input=True,
        cartridge_sha256=budget['cartridge_sha256'])
    out=R/'build/attack-fuzz'/f'avr-{"god-" if args.safety_only else ""}m{args.match:02}-s{args.seed:08x}.json'
    out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='recent_updates'},indent=2))
finally:
    p.cmd('PAUSE');p.cmd('BREAK CLEAR ALL');p.cmd('EMU_SET frame_limiter 1')
