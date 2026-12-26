"""Continue the tested nighttime scene's next profile into a working fight."""
import hashlib,json
import playable_probe as p

O=p.O
try:
    assert p.var('po_scene')==46 and not p.var('po_error'),'Run the training emulator test first'
    p.cmd('WATCH CLEAR ALL');p.cmd('EMU_SET frame_limiter 0')
    p.cmd('SET_INPUT 0 8 24');p.run(24);p.cmd('SET_INPUT 0 0 2');p.run(2)
    for _ in range(20):
        if not p.var('po_scene') and not p.var('po_loading'):break
        assert not p.var('po_error'),p.var('po_error')
        p.run(100)
    assert not p.var('po_scene') and not p.var('po_loading') and not p.var('po_error')
    expected_lines=json.loads((O/'budget.json').read_text())['display_lines']
    assert p.var('po_opponent')==7 and p.var('render_lines_count')==expected_lines
    start=p.var('po_ticks',2);reads=p.var('po_sd_reads',2)
    p.run(120);elapsed=(p.var('po_ticks',2)-start)&65535
    assert abs(elapsed-120)<=3,elapsed
    assert p.var('po_sd_reads',2)==reads and not p.var('po_error')
    p.cmd('SET_INPUT 0 1 12');p.run(12);p.cmd('SET_INPUT 0 0 2');p.run(20)
    assert not p.var('po_error') and not p.var('po_scene')
    report=dict(passed=True,match=7,live_ticks_in_120_fields=elapsed,no_fight_sd_reads=True,
        full_display_restored=True,gameplay_after_training_verified=True,
        elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
        cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
    (O/'training-handoff-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
finally:
    p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1')
