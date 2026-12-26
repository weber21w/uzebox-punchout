"""Summarize paired diagnostic results; never treats them as a full-game budget."""
from pathlib import Path
import hashlib
import json
import statistics

R=Path(__file__).resolve().parents[1]
O=R/'default/128k-avr-benchmark'
before=json.loads((O/'assembly-before/cached-validation.json').read_text())
after=json.loads((O/'cached-validation.json').read_text())
sequence=json.loads((O/'sequence-validation.json').read_text())
assembly=json.loads((O/'decode-assembly-validation.json').read_text())
assert assembly['passed'] and before['passed'] and after['passed'] and sequence['passed']
assert assembly['elf_sha256']==hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()


def select(report,interrupts,cold):
    return [c for m in report['matches'] for c in m['cases']
            if c['mode']==3 and c['interrupts']==interrupts and c['cold']==cold]


def cost(cases,field):
    values=[c[field] for c in cases]
    return dict(min=min(values),max=max(values),mean=statistics.mean(values))


result=dict(passed=True,diagnostic_only=True,assembly=assembly,
            elf_sha256=assembly['elf_sha256'],
            playable_sha256=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest(),
            full_game_flash_verified=False,full_game_ram_verified=False,
            cache_scanned_pose_pinning_verified=False)
for name,interrupts,cold,field in [('cold_cpu',False,True,'cycles'),('resident_cpu',False,False,'cycles'),
                                   ('cold_fields',True,True,'fields'),('resident_fields',True,False,'fields')]:
    old=select(before,interrupts,cold);new=select(after,interrupts,cold)
    assert [(c['pose'],c['mode']) for c in old]==[(c['pose'],c['mode']) for c in new]
    a=cost(old,field);b=cost(new,field)
    result[name]=dict(before=a,after=b,reduction_percent=100*(1-b['mean']/a['mean']))
seq=[c for m in sequence['matches'] for c in m['cases']]
result['synthetic_pose_order_sequence']=dict(poses=len(seq),fields=cost(seq,'fields'),
        total_misses=sum(c['misses'] for c in seq),rows_verified=sum(m['rows_verified'] for m in sequence['matches']),
        actual_gameplay_trace=False)
result['diagnostic_budget']=json.loads((O/'budget.json').read_text())
(O/'assembly-optimization-summary.json').write_text(json.dumps(result,indent=2)+'\n')
(O/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('assembly','diagnostic_budget')},indent=2))
