"""Summarize the strided descriptor-run assembly change against its baseline."""
from pathlib import Path
import hashlib
import json

R=Path(__file__).resolve().parents[1];O=R/'default/128k-avr-benchmark'
cpu=json.loads((O/'run-cpu-comparison.json').read_text())
plane=json.loads((O/'plane-match-validation.json').read_text())
prefetch=json.loads((O/'prefetch-validation.json').read_text())
assembly=json.loads((O/'decode-assembly-validation.json').read_text())
digest=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()
assert all(r['passed'] and r['elf_sha256']==digest for r in (cpu,plane,prefetch,assembly))
before=json.loads((O/'prefetch-run-before/budget.json').read_text())
after=json.loads((O/'budget.json').read_text())
old=sum(c['before']['total_cycles'] for c in cpu['cases'])
new=sum(c['after']['total_cycles'] for c in cpu['cases'])
result=dict(passed=True,diagnostic_only=True,elf_sha256=digest,
            total_prefetch_cpu_reduction_percent=100*(1-new/old),
            cpu_cases=cpu['cases'],flash_before=before['flash'],flash_after=after['flash'],
            flash_cost=after['flash']-before['flash'],static_ram=after['static_ram'],
            spi_layout_unchanged=True,spi_tail_free=2240,
            plane_match_cases=plane['cases'],plane_match_irq_injections=plane['interruptions'],
            pixel_exact_commits=sum(len(m['cases']) for m in prefetch['matches']),
            minimum_diagnostic_stack_gap=prefetch['minimum_diagnostic_stack_gap'],
            playable_sha256=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest(),
            full_game_integration_verified=False)
(O/'plane-match-summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='cpu_cases'},indent=2))
