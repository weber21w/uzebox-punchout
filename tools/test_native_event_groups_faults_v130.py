#!/usr/bin/env python3
"""Interrupt actual combined event/group stores, ready state and event copy."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    previous = ROOT / 'tools/test_native_fused_event_faults_v124.py'
    source = previous.read_text()

    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    change('import test_native_fused_events_renderer_v124 as fused', 'import test_native_streaming_foreground_v126 as fused')
    change("for site in ('event-store','ready-landed','copy-store'):", "for site in ('event-store','group-store','ready-landed','copy-store'):")
    old = "                selected=(site=='event-store' and fused_phase=='mapper' and op=='st' and operands==['Z','r18'] and WORK+120<z<WORK+138) or (site=='copy-store' and fused_phase=='copy' and op=='st' and operands==['X+','r18'] and WORK<=x<WORK+18)"
    change(old, '''                at=None
                if op in ('st','std'):
                    dest=operands[0];base=26 if dest.startswith('X') else 28 if dest.startswith('Y') else 30
                    at=(r[base]|r[base+1]<<8)+(int(dest[2:]) if len(dest)>2 and dest[1]=='+' else 0)
                wrote_value=op in ('st','std') and operands[1]=='r18' and r[18]!=0
                selected=(site=='event-store' and fused_phase=='mapper' and wrote_value and WORK+120<at<WORK+138) or (site=='group-store' and fused_phase=='mapper' and wrote_value and WORK+370<=at<WORK+388) or (site=='copy-store' and fused_phase=='copy' and op=='st' and operands==['X+','r18'] and WORK<=x<WORK+18)''')
    old = "old + \"\\n    bind(ROOT/'tools/test_native_fused_event_faults_v124.py')\""
    change(old, old + " + \"\\n    bind(ROOT/'tools/test_native_event_groups_faults_v130.py')\"")
    exec(compile(source, str(previous), 'exec'), dict(__name__='__main__', __file__=str(Path(__file__))))


if __name__ == '__main__':
    main()
