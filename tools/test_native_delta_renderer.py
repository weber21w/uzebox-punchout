#!/usr/bin/env python3
"""Execute selective snapshots with the original complete graphics producer."""
from pathlib import Path
import test_native_reused_renderer as original
import test_native_batch_patch_renderer as batched
ROOT=Path(__file__).resolve().parents[1]

TAIL_ALIASES=r'''
        # Each of the four newly owned tail bytes must participate in
        # admission. The old34-byte prefix ends before the FG arena here.
        for extra_overlap in range(1,5):
            restore(*warm);at=FGROWS-38+extra_overlap
            mem[at:at+38]=mem[REUSE:REUSE+38];before=bytes(mem)
            changed_args=dict(args);changed_args[22]=at&255;changed_args[23]=at>>8
            regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};regs.update(changed_args);final={}
            run(program,symbols['PO_NativeImmutableReusedFight_Run'],mem,0,0,0,0,registers=regs,registers_out=final,
                flash=flash,hardware_stack=True,max_steps=2000000,io_read=bus.read,io_write=bus.write)
            assert final[24]==0 and final[1]==0 and all(final[r]==regs[r] for r in (*range(2,18),28,29))
            assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
            assert not bus.reads and not bus.stores and mem[0x60:0xf00]==before[0x60:0xf00]
            fault_counts['delta-tail-preflight-rejection']+=1
        restore(*warm)
'''

def main():
    # Reuse the frozen adaptive/adjacent-row assertions. Delta snapshot writes
    # may be fewer, but command writes and their exact address order cannot.
    checks=original.CHECKS.replace('dirty>64','dirty>127').replace('dirty<=64','dirty<=127').replace('len(dirty)>64','len(dirty)>127')
    needle='        saved=(bytes(mem),bytes(bus.image));restore(*ready)';assert checks.count(needle)==1
    checks=checks.replace(needle,"        bind(ROOT/'tools/test_native_delta_renderer.py')\n"+needle)
    needle='        if a.faults:';assert checks.count(needle)==1
    checks=checks.replace(needle,TAIL_ALIASES+'\n'+needle)
    original.CHECKS=checks
    # The reusable test's transform owns SPANS. Patch its source-derived
    # literal once at execution, keeping every original source untouched.
    def compile_variant(source,filename,mode,*args,**kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            old='SPANS=((REUSE,34),';assert source.count(old)==1
            source=source.replace(old,'SPANS=((REUSE,38),')
        return compile(source,filename,mode,*args,**kwargs)
    original.compile=compile_variant
    try:batched.main()
    finally:del original.compile

if __name__=='__main__':main()
