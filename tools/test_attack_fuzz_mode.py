"""Prove test-only invulnerability and replay the buffered-punch regression."""
import json,subprocess
from pathlib import Path
from nes_fight_reference import NesFight,capture
from fuzz_fight_reactions import O,run_case,stream

R=Path(__file__).resolve().parents[1]
# Native Kaiser really reaches an incoming contact; suppress it before hit
# resolution, rather than healing Mac after a reaction has already started.
nes=NesFight(1,invincible=True);entry=nes.entry
(O/'entry.bin').write_bytes(entry)
port=subprocess.check_output([str(O/'replay.exe'),'1',str(O/'entry.bin')],input=bytes(900))
for tick in range(900):
    state=nes.frame(0)
    assert state[0x391]==96 and port[tick*2048+0x391]==96,('damage in God mode',tick)
    assert (state[0x50]&127) not in (16,67) and (port[tick*2048+0x50]&127) not in (16,67),('hit reaction in God mode',tick)
assert nes.incoming_suppressed>0,'Invulnerability did not encounter any punches'
# The original accepts this held B at update 194, after the preceding punch
# and opponent reaction finish. The extra port stun gate used to discard it.
replay=stream(0x504f0000,194)
assert len(replay)==194
result=run_case(0,0x504f0000,len(replay),replay)
assert 'first_difference' not in result,result
report=dict(passed=True,invulnerable_updates=900,incoming_contacts_suppressed=nes.incoming_suppressed,
    buffered_followup_replay_updates=len(replay),production_invincibility=False)
(O/'mode-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
