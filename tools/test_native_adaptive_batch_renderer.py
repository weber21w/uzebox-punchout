#!/usr/bin/env python3
"""Compare adaptive preparations to full production for every tested field."""
import test_native_reused_renderer as original
import test_native_batch_patch_renderer as batched
if __name__=='__main__':
    checks=original.CHECKS.replace('dirty>64','dirty>127').replace('dirty<=64','dirty<=127').replace('len(dirty)>64','len(dirty)>127')
    needle='        saved=(bytes(mem),bytes(bus.image));restore(*ready)';assert checks.count(needle)==1
    checks=checks.replace(needle,"        bind(ROOT/'tools/test_native_adaptive_batch_renderer.py')\n"+needle)
    original.CHECKS=checks
    batched.main()
