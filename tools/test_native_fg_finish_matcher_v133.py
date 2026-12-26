#!/usr/bin/env python3
"""Run the frozen matcher corpus against v132 C-finish and v133 ASM-finish."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    path=ROOT/'tools/test_native_fg_coalesced_v132.py'
    source=path.read_text()
    def change(old,new):
        nonlocal source
        assert source.count(old)==1,(old,source.count(old))
        source=source.replace(old,new)
    change("((args.baseline, 'PO_NativeForegroundVector_Find'),", "((args.baseline, 'PO_NativeForegroundStream_Find'),")
    change('range(SCRATCH, SCRATCH + 34)', 'range(SCRATCH, SCRATCH + 49)')
    change('mem[ARENA + 383:ARENA + 432]', 'mem[ARENA + 398:ARENA + 432]')
    change('only_new_scratch349_to382_may_differ=True', 'only_new_scratch349_to397_may_differ=True')
    change('actual_original_and_coalesced_AVR_and_kernel_SPI=True', 'actual_v132_C_finish_and_v133_ASM_finish_AVR_and_kernel_SPI=True')
    change("ROOT / 'tools/generate_native_fg_coalesced_v132.py',", "ROOT / 'tools/generate_native_fg_coalesced_v132.py', ROOT / 'tools/test_native_fg_coalesced_v132.py', ROOT / 'tools/generate_native_fg_finish_v133.py',")
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(Path(__file__))))


if __name__=='__main__':main()
