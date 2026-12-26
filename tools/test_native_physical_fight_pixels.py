#!/usr/bin/env python3
"""Compare every sampled row after actual legacy font placement correction."""
from pathlib import Path
from test_native_stable_fight_pixels import variant
ROOT=Path(__file__).resolve().parents[1]


def main():
    base=ROOT/'tools/test_native_solo_mac_pixels.py';source=variant(base.read_text())
    old="host=ROOT/'build/native-stable-fight-rows-host-v72'";assert source.count(old)==1
    source=source.replace(old,"host=ROOT/'build/native-physical-fight-rows-host-v73'")
    old='    requested=list(unique.values())';assert source.count(old)==1
    source=source.replace(old,'''    requested=[dict(match=c['match'],profile=c['profile'],snapshot=f['snapshot'],
        y=y,tired=tired,was_missing=unique.get((c['match'],c['profile'],f['snapshot'],y,tired),{}).get('was_missing',False))
        for c in current['cases'] for f in c['fields'] for y in range(80,224) for tired in (0,1)]''')
    old="kind='tired_foreground_palette_alias' if tired";assert source.count(old)==1
    source=source.replace(old,"kind='referee_font_pixels' if matched==13 and 136<=y<184 else 'tired_foreground_palette_alias' if tired")
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_physical_fight_pixels.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))


if __name__=='__main__':main()
