#!/usr/bin/env python3
"""Interrupt private matcher entry, actual key-chunk byte and fixed finish."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    previous = ROOT / 'tools/test_native_streaming_faults_v126.py'
    source = previous.read_text()

    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    change("for site in ('group-ready','fullkey-copy','row-ready'):", "for site in ('coalesced-entry','coalesced-key-chunk','coalesced-finish'):")
    change("                if pc==symbols['PO_NativeStreamingForeground_FullKey']:stream_copy=True",
           "                if pc==symbols['PO_NativeForegroundStream_Find']:stream_copy=True")
    change("                selected=site=='row-ready' and pc==symbols['PO_NativeStreamingForeground_RowReady'] and r[24]==1",
           "                selected=(site=='coalesced-entry' and pc==symbols['PO_NativeForegroundStream_Find']) or (site=='coalesced-finish' and pc==symbols['PO_NativeForegroundFixed_Finish'])")
    old = "                if site=='fullkey-copy' and stream_copy and address is not None and WORK+36<=address<WORK+341:selected=True"
    change(old, "                if site=='coalesced-key-chunk' and stream_copy and address==FGROWS+354:\n                    selected=True")
    old = "old + \"\\n    bind(ROOT/'tools/test_native_streaming_faults_v126.py')\""
    change(old, old + " + \"\\n    bind(ROOT/'tools/test_native_fg_coalesced_faults_v132.py')\"")
    exec(compile(source, str(previous), 'exec'), dict(__name__='__main__', __file__=str(Path(__file__))))


if __name__ == '__main__':
    main()
