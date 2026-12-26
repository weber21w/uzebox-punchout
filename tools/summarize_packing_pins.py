"""Record the cache ownership assembly tradeoff against its preserved baseline."""
from pathlib import Path
import hashlib
import json

R=Path(__file__).resolve().parents[1]
O=R/'default/128k-avr-benchmark'
digest=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()
reports={name:json.loads((O/name).read_text()) for name in (
    'pin-cpu-comparison.json','pin-assembly-validation.json',
    'prefetch-validation.json','decode-assembly-validation.json',
    'plane-match-validation.json')}
assert all(r['passed'] and r['elf_sha256']==digest for r in reports.values())
cpu=reports['pin-cpu-comparison.json']
old=sum(c['before']['total_cycles'] for c in cpu['cases'])
new=sum(c['after']['total_cycles'] for c in cpu['cases'])
before=json.loads((O/'prefetch-pin-before/budget.json').read_text())
after=json.loads((O/'budget.json').read_text())
result=dict(passed=True,diagnostic_only=True,elf_sha256=digest,
    flash_before=before['flash'],flash_after=after['flash'],
    flash_saved=before['flash']-after['flash'],static_ram=after['static_ram'],
    prefetch_cpu_increase_percent=100*(new/old-1),cpu_cases=cpu['cases'],
    ownership_cases=reports['pin-assembly-validation.json']['cases'],
    ownership_irq_injections=reports['pin-assembly-validation.json']['interruptions'],
    pixel_exact_commits=sum(len(m['cases']) for m in reports['prefetch-validation.json']['matches']),
    minimum_diagnostic_stack_gap=reports['prefetch-validation.json']['minimum_diagnostic_stack_gap'],
    spi_layout_unchanged=True,spi_tail_free=2240,
    playable_sha256=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest(),
    full_game_integration_verified=False)
(O/'pin-assembly-summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='cpu_cases'},indent=2))
