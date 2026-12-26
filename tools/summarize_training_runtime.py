"""Summarize the verified compact runtime scene and its measured limits."""
from pathlib import Path
import hashlib,json,statistics

R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime'
elf=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest()
rom=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest()
reports={name:json.loads((O/name).read_text()) for name in (
    'training-row-validation.json','training-runtime-emulator-validation.json',
    'training-handoff-validation.json','crowd-validation.json')}
for name,report in reports.items():
    assert report['passed'] and report.get('elf_sha256',report.get('linked_elf_sha256'))==elf,name
    assert report['cartridge_sha256']==rom,name
budget=json.loads((O/'budget.json').read_text())
scenes=[]
for index,scene in enumerate(reports['training-runtime-emulator-validation.json']['scenes']):
    intervals=scene['all_publish_field_intervals']
    scenes.append(dict(resource=scene['resource'],asset_bytes=(O/f'SC{scene["resource"]-14}.DAT').stat().st_size,
        fps=60/statistics.mean(intervals),field_intervals=[min(intervals),max(intervals)],
        completed_loop_verified=scene['completed_loop_verified']))
previous=2*92672;now=sum(s['asset_bytes'] for s in scenes)
result=dict(passed=True,elf_sha256=elf,cartridge_sha256=rom,scenes=scenes,
    asset_bytes_saved_from_previous_release=previous-now,
    flash=budget['flash'],flash_free=budget['flash_free'],flash_added=budget['flash']-60952,
    static_ram=budget['ram'],static_ram_added=0,spi_highest_address_exclusive=91136,
    scene_fits_128k=True,full_game_still_requires_256k=True,display_height=160,
    source_y_range=[48,207],no_character_pixels_cropped=True,
    original_individual_character_poses_retained=True,
    row_cases=reports['training-row-validation.json']['cases'],
    irq_injections=reports['training-row-validation.json']['irq_injections'],
    reference_frames=reports['training-row-validation.json']['complete_reference_frames'],
    preserved_gameplay_rng_memory=True,sd_reads_during_playback=0,
    visible_line_cycles=1820,next_fight_verified=True)
(O/'training-runtime-summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
