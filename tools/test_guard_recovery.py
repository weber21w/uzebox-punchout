"""Replay original guard requests and blocked-punch handoffs without resync."""
import json
from fuzz_fight_reactions import O,build,run_case

build()
# Stop immediately before the next independently saved disagreement. These
# prefixes include the old update-21 guard and update-34 recovery failures.
cases=((0,0x504f0000,768),(0,0x504f0001,768),
       (1,0x504f0000,768),(1,0x504f0001,768))
results=[]
for match,seed,frames in cases:
    result=run_case(match,seed,frames)
    assert 'first_difference' not in result,result
    results.append(result)
report=dict(passed=True,logical_updates=sum(x['compared_updates'] for x in results),
            cases=results,test_only_invincibility=True,
            normalization='Queued heart target; native HUD application can lag one update.')
(O/'guard-recovery-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
