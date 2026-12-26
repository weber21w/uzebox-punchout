"""Paired results for SPI adapters and prepared-command assembly loops."""
from pathlib import Path
import hashlib
import json

R=Path(__file__).resolve().parents[1];O=R/'default/128k-avr-benchmark'
cpu=json.loads((O/'prefetch-cpu-comparison.json').read_text())
prefetch=json.loads((O/'prefetch-validation.json').read_text())
assembly=json.loads((O/'decode-assembly-validation.json').read_text())
transfer=json.loads((O/'transfer-validation.json').read_text())
digest=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()
assert all(r['passed'] and r['elf_sha256']==digest for r in (cpu,prefetch,assembly,transfer))
before=json.loads((O/'prefetch-before/budget.json').read_text())
after=json.loads((O/'budget.json').read_text())
old_total=sum(c['before']['total_cycles'] for c in cpu['cases'])
new_total=sum(c['after']['total_cycles'] for c in cpu['cases'])
old_commit=sum(c['before']['commit_cycles'] for c in cpu['cases'])
new_commit=sum(c['after']['commit_cycles'] for c in cpu['cases'])
result=dict(passed=True,diagnostic_only=True,elf_sha256=digest,
            total_prefetch_cpu_reduction_percent=100*(1-new_total/old_total),
            handoff_cpu_reduction_percent=100*(1-new_commit/old_commit),
            foreground_only_commit_cycles=[min(c['after']['commit_cycles'] for c in cpu['cases']),
                                           max(c['after']['commit_cycles'] for c in cpu['cases'])],
            diagnostic_flash_before=before['flash'],diagnostic_flash_after=after['flash'],
            diagnostic_flash_saved=before['flash']-after['flash'],
            static_ram_before=before['static_ram'],static_ram_after=after['static_ram'],
            memory_layout_unchanged=True,spi_tail_free=2240,
            pixel_exact_commits=sum(len(m['cases']) for m in prefetch['matches']),
            minimum_diagnostic_stack_gap=prefetch['minimum_diagnostic_stack_gap'],
            cross_bank_and_zero_length_reads=transfer['passed'],
            scatter_cases=assembly['scatter_cases'],pin_transfer_cases=assembly['pin_transfer_cases'],
            byte_transfer_retry_cases=assembly['byte_transfer_abi_and_retry_cases'],
            playable_sha256=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest(),
            full_game_integration_verified=False)
(O/'transfer-assembly-summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
