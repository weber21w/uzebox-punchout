#!/usr/bin/env python3
"""Interrupt an actual cached-row store and require fail-closed cold recovery."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    previous = ROOT / 'tools/test_native_streaming_faults_v126.py'
    source = previous.read_text()

    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    change("for site in ('group-ready','fullkey-copy','row-ready'):", "for site in ('admitted-row-store',):")
    old = "                if pc==symbols['PO_NativeStreamingForeground_FullKey']:stream_copy=True\n"
    change(old, '''                if site=='fullkey-copy' and pc==symbols['PO_NativeStreamingForeground_FullKey']:stream_copy=True
                if site=='admitted-row-store' and pc==symbols['PO_NativeStreamingForeground_RowAdmitted']:
                    stream_copy=mm[FGROWS+339]==214 and mm[FGROWS+335]<=r[22]<mm[FGROWS+336]
''')
    old = "                if site=='fullkey-copy' and stream_copy and address is not None and WORK+36<=address<WORK+341:selected=True\n"
    change(old, old + "                if site=='admitted-row-store' and stream_copy and address==(r[16]|r[17]<<8)+8:selected=True\n")
    old = "old + \"\\n    bind(ROOT/'tools/test_native_streaming_faults_v126.py')\""
    change(old, old + " + \"\\n    bind(ROOT/'tools/test_native_streaming_admitted_faults_v128.py')\"")
    exec(compile(source, str(previous), 'exec'), dict(__name__='__main__', __file__=str(Path(__file__))))


if __name__ == '__main__':
    main()
