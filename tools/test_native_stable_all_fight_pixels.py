#!/usr/bin/env python3
"""Execute fonts and compare every sampled fight row, beyond prior failures."""
from pathlib import Path
from test_native_stable_fight_pixels import variant
ROOT=Path(__file__).resolve().parents[1]


def main():
    base=ROOT/'tools/test_native_solo_mac_pixels.py'
    source=variant(base.read_text())
    old='    requested=list(unique.values())';assert source.count(old)==1
    source=source.replace(old,'''    requested=[dict(match=c['match'],profile=c['profile'],snapshot=f['snapshot'],
        y=y,tired=tired,was_missing=unique.get((c['match'],c['profile'],f['snapshot'],y,tired),{}).get('was_missing',False))
        for c in current['cases'] for f in c['fields'] for y in range(80,224) for tired in (0,1)]''')
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_stable_all_fight_pixels.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))


if __name__=='__main__':main()
