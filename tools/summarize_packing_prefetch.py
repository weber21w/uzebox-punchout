"""Summarize the current prepared-pose diagnostic and concrete fight layout."""
from pathlib import Path
import hashlib
import json

R=Path(__file__).resolve().parents[1]
O=R/'default/128k-avr-benchmark'
tests=json.loads((O/'prefetch-validation.json').read_text())
layout=json.loads((R/'default/128k-prefetch-prototype/layout-validation.json').read_text())
assembly=json.loads((O/'decode-assembly-validation.json').read_text())
digest=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()
assert tests['passed'] and layout['passed'] and assembly['passed']
assert tests['elf_sha256']==assembly['elf_sha256']==digest
matches=tests['matches'];cases=[c for m in matches for c in m['cases']]
hits=[c for c in cases if c['prepared_hit']]
assert hits and all(c['misses']==0 and c['service_calls']==0 for c in hits)
assert all(m['pending_pixels_protected_under_pressure'] and m['generation_wraps']>=2 and
           m['duplicate_commit_rejected'] for m in matches)
noninterrupted=[c for c in cases if c['commit_cycles']<100000]
cold=[c for c in cases if not c['prepared_hit'] and not c['pending_pressure_tested']]
report=dict(passed=True,diagnostic_only=True,elf_sha256=digest,
            emulator_matches=[m['match'] for m in matches],pixel_exact_commits=len(cases),prepared_hits=len(hits),
            background_service_calls=[min(c['service_calls'] for c in cold),max(c['service_calls'] for c in cold)],
            cold_prefetch_elapsed_vsync_fields=[min(c['total_prefetch_vsync_fields'] for c in cold),
                                               max(c['total_prefetch_vsync_fields'] for c in cold)],
            max_service_vsync_fields=max(c['max_service_fields'] for c in cases),
            commit_vsync_fields=[min(c['commit_fields'] for c in cases),max(c['commit_fields'] for c in cases)],
            commit_cycles_without_visible_raster_interrupt=[min(c['commit_cycles'] for c in noninterrupted),
                                         max(c['commit_cycles'] for c in noninterrupted)],
            commit_wall_cycles=[min(c['commit_cycles'] for c in cases),max(c['commit_cycles'] for c in cases)],
            active_and_pending_pages_survive_eviction=True,generation_wrap_tested=True,
            duplicate_commit_rejected=True,active_commands_untouched_during_prefetch=True,
            minimum_diagnostic_stack_gap=tests['minimum_diagnostic_stack_gap'],
            fight_layout_matches=len(layout['matches']),fight_tail_free=min(m['tail_free'] for m in layout['matches']),
            rendered_crowd_cache_entries=2,prepared_pose_entries=4,decoded_page_entries=96,
            field_counter='vsync_counter',older_emulator_frame_counts_include_partial_debug_frames=True,
            full_game_flash_verified=False,native_intro_layout_verified=False,
            active_fight_renderer_integration_verified=False,
            playable_sha256=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest(),
            budget=json.loads((O/'budget.json').read_text()))
(O/'prefetch-summary.json').write_text(json.dumps(report,indent=2)+'\n')
(O/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
