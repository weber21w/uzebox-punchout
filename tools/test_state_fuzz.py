"""Check that mortal replay, invulnerability, and failure replay stay distinct."""
import hashlib,json,sys
from pathlib import Path
import fuzz_fight_states as f

f.O=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else f.R/'build/state-fuzz/priority-fix'
state=json.loads((f.O/'build-state.json').read_text())
assert state['source_sha256']==f.source_digest()
assert state['tool_sha256']==hashlib.sha256(Path(f.__file__).read_bytes()).hexdigest()
god=f.run_case(1,'fresh','idle',True,0x53544100,256,prefix='selftest-')
assert not god['first_difference'] and god['compared_updates']==256,god
mortal=f.run_case(1,'fresh','idle',False,0x53544100,256,prefix='selftest-')
assert not mortal['first_difference'] and mortal['compared_updates']==256,mortal
trace=json.loads((f.O/(mortal['case']+'.json')).read_text())['recent_updates'][-1]
assert trace['nes']['391']<96 and trace['port']['391']<96,'Mortal build still suppresses damage'
assert god['incoming_hits_suppressed']>0 and mortal['incoming_hits_suppressed']==0
assert mortal['reference_events']['mac_damage']>0
# Keep failure replay coverage after repairing the original incoming-hit bug.
failure=f.run_case(0,'stars','uppercuts',False,0x53544100,256,prefix='selftest-failure-')
assert failure['first_difference'] and failure['first_difference']['update']==37,failure
again=f.run_case(0,'stars','uppercuts',False,0x53544100,256,
    (f.O/failure['entry_file']).read_bytes(),(f.O/failure['input_file']).read_bytes(),'selftest-replay-')
assert again['first_difference']==failure['first_difference']
assert again['entry_sha256']==failure['entry_sha256'] and again['input_sha256']==failure['input_sha256']
for buttons,script in ((0xc0,9),(0xc8,11)):
    result=f.run_case(0,'fresh','mixed',True,0x53544100,2,buttons=bytes((buttons,buttons)),prefix=f'selftest-priority-{buttons:02x}-')
    assert not result['first_difference'],result
    row=json.loads((f.O/(result['case']+'.json')).read_text())['recent_updates'][-1]
    assert row['nes']['050']==row['port']['050']==script
    assert row['nes']['0d5']==row['port']['0d5']==1
    assert row['nes']['0d7']==row['port']['0d7']==0x81
report=dict(passed=True,mortal_damage_verified=True,invulnerability_verified=True,
            deterministic_failure_replay=True,simultaneous_punch_priority=True,source_sha256=f.source_digest())
(f.O/'harness-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
