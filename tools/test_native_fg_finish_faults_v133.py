#!/usr/bin/env python3
"""Interrupt actual private finish entry, raw read, decode and output commit."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    previous = ROOT / 'tools/test_native_streaming_faults_v126.py'
    source = previous.read_text()

    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    change("for site in ('group-ready','fullkey-copy','row-ready'):",
           "for site in ('finish-entry','finish-raw-byte','finish-temporary','finish-commit'):")
    change("                if pc==symbols['PO_NativeStreamingForeground_FullKey']:stream_copy=True",
           "                if pc==symbols['PO_NativeForegroundStream_Finish']:stream_copy=True")
    change("                selected=site=='row-ready' and pc==symbols['PO_NativeStreamingForeground_RowReady'] and r[24]==1",
           "                selected=site=='finish-entry' and pc==symbols['PO_NativeForegroundStream_Finish']")
    change("                if site=='fullkey-copy' and stream_copy and address is not None and WORK+36<=address<WORK+341:selected=True",
           """                if stream_copy:
                    if site=='finish-raw-byte' and address==FGROWS+354:selected=True
                    if site=='finish-temporary' and address==FGROWS+397:selected=True
                    if site=='finish-commit' and address==FGROWS+307:selected=True""")
    old = "old + \"\\n    bind(ROOT/'tools/test_native_streaming_faults_v126.py')\""
    change(old, old + " + \"\\n    bind(ROOT/'tools/test_native_fg_finish_faults_v133.py')\"")
    exec(compile(source, str(previous), 'exec'), dict(__name__='__main__', __file__=str(Path(__file__))))


if __name__ == '__main__':main()
