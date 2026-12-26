#!/usr/bin/env python3
"""Measure complete-source retention using the paired real-SPI/ISR suite.

The full144-slot capacity and source IDs are unchanged. Inputs remain the
existing fixture's semantic rows, NOT live gameplay or final field pacing.
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def retained_variant(source):
    def replace(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    replace("'NativePairCommands.c','PunchOutNativeDirectRaster.c'", "'NativeRetainedCommands.c','PunchOutNativeDirectRaster.c'")
    replace("'NativePairCommandPush.s'", "'NativeRetainedCommandPush.s'")
    replace("if path.name=='NativePairCommands.c'", "if path.name=='NativeRetainedCommands.c'")
    # Keep the standard ABI assertions compiled; the unused literal planner is
    # collected. The selected assembly miss policy performs no metadata IO.
    replace("    for event in ('read','write'):", "    for event in ('read','write'):")
    replace("                initial=bytes(mem);outcomes=[]", """                if event=='read':
                    # Deferred miss reads occur at Finish, after all pins.
                    bus=CacheSPI(bytearray(unit_image),mem)
                    for _ in range(12,144):
                        assert call('PO_NativeDirectCommands_Push',{24:0x40,25:7,22:0,23:7})[0]
                    unit_fault_image=bytes(bus.image)
                else:unit_fault_image=unit_image
                initial=bytes(mem);outcomes=[]""")
    replace("                    mem[:]=initial;bus=CacheSPI(bytearray(unit_image),mem);fault=(event,mode,permanent);fault_seen=0", "                    mem[:]=initial;bus=CacheSPI(bytearray(unit_fault_image),mem);fault=(event,mode,permanent);fault_seen=0")
    replace("                    result,_=call(name,{24:0x40,25:7,22:0,23:7})", "                    result,_=call('PO_NativeDirectCommands_Finish' if event=='read' else name,{24:0x40,25:7,22:0x10 if event=='read' else 0,23:7})")
    replace("        assert trim_out==bus.image[command+9]", "        assert trim_out==bus.image[command+9] and masked_rows==0")
    replace("        paired_cache=True", "        all_nonzero_sources_retained=True,no_direct_literal_planning_in_Push=True,paired_cache=True")
    replace("    for path,digest in bindings.items():assert", "    for path in (ROOT/'tools/test_native_retained_source_video.py',ROOT/'src/NativePairCommands.c',ROOT/'src/NativePairCommandPush.s'):bind(path)\n    for path,digest in bindings.items():assert")
    replace("print('PASS paired hybrid field',scenario,clocks,flush=True)", "print('PASS complete-source paired field',scenario,clocks,flush=True)")
    return source


def main():
    base = ROOT/'tools/test_native_source_pair_video.py'
    source = base.read_text()
    old = "    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))"
    assert source.count(old) == 1
    source = source.replace(old, "    source=retained_variant(source)\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),retained_variant=retained_variant))


if __name__ == '__main__':
    main()
