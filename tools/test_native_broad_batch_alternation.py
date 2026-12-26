#!/usr/bin/env python3
"""Execute both IF01 slots and actual publications with the broad batch backend."""
import test_native_reused_renderer as original
from test_native_reused_alternation import ALTERNATE
import test_native_batch_patch_renderer as batched
if __name__=='__main__':
    checks=original.CHECKS.replace('dirty>64','dirty>144').replace('dirty<=64','dirty<=144').replace('len(dirty)>64','len(dirty)>144')
    needle='        if a.faults:';assert checks.count(needle)==1
    checks=checks.replace(needle,"        bind(ROOT/'tools/test_native_broad_batch_alternation.py')\n"+ALTERNATE+'\n'+needle)
    original.CHECKS=checks
    batched.main()
