"""Exercise the new pose decoder with each resident fighter in the cartridge."""
from playable_probe import *
import sys

def press(mask):
    cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)

results=[]
reuse_title='--reuse-title' in sys.argv
selected=[int(a) for a in sys.argv[1:] if a!='--reuse-title']
for match in selected or range(14):
    cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0')
    if reuse_title and results:
        # Return through the real pause menu; each fighter is still loaded
        # afresh, while avoiding replaying the opening 14 times.
        press(4);assert var('po_pause')==1,state()
        press(128);assert var('po_pause')==2,state()
        press(8)
        for _ in range(240):
            if var('po_scene')==14 and not var('po_loading') and var('po_enabled'):break
            run(20)
        else:raise AssertionError(state())
    else:cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
    cmd(f'WRITE_MEM SRAM {symbols["po_opponent"]&4095} {match}');press(4)
    for _ in range(180):
        if var('po_enabled') and not var('po_loading') and not var('po_scene'):break
        run(20)
    else:raise AssertionError(state())
    press(8);run(20)
    assert var('po_opponent')==match and not var('po_error'),state()
    reads=var('po_sd_reads',2);ticks=var('po_ticks',2);poses=set()
    for mask in (17,0,272,64,0,128,256,8):
        cmd(f'SET_INPUT 0 {mask} 24');run(24);poses.add(var('po_pose'))
        assert not var('po_error'),state()
    cmd('SET_INPUT 0 0 2');run(2)
    assert var('po_sd_reads',2)==reads,state()
    assert ((var('po_ticks',2)-ticks)&65535)>100,state()
    cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
    for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
    assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),(match,rows)
    cmd('SCANLINE_PROFILE DISABLE')
    if match in (2,11):cmd(f'SCREENSHOT {O/f"pose-asm-{match}.png"}')
    result=dict(match=match,poses=sorted(poses),ticks=(var('po_ticks',2)-ticks)&65535,scanline_cycles=1820)
    results.append(result);print(result,flush=True)
heap=symbols['__heap_start'];gap=bytearray()
for a in range(heap,0x1100,128):gap+=read(a,min(128,0x1100-a))
untouched=next((i for i,b in enumerate(gap) if b!=0xa5),len(gap));assert untouched>=80,untouched
report=dict(passed=True,matches=results,minimum_stack_gap=untouched,reused_title=reuse_title)
(O/'pose-assembly-emulator-validation.json').write_text(json.dumps(report,indent=2))
cmd('PAUSE');print(report)
