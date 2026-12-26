#!/usr/bin/env python3
"""Strict physical comparison of all sampled rows including fixed edge draws."""
from pathlib import Path
from test_native_stable_fight_pixels import variant as stable_variant
ROOT=Path(__file__).resolve().parents[1]


def main():
    base=ROOT/'tools/test_native_solo_mac_pixels.py';source=stable_variant(base.read_text())
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("host=ROOT/'build/native-stable-fight-rows-host-v72'", "host=ROOT/'build/native-edge-fight-rows-host-v74'")
    replace('    requested=list(unique.values())', '''    requested=[dict(match=c['match'],profile=c['profile'],snapshot=f['snapshot'],
        y=y,tired=tired,was_missing=unique.get((c['match'],c['profile'],f['snapshot'],y,tired),{}).get('was_missing',False))
        for c in current['cases'] for f in c['fields'] for y in range(80,224) for tired in (0,1)]''')
    replace("font/'solo.elf'):", "font/'solo.elf',ROOT/'build/native-fight-edge-font-v74/edge.elf'):")
    replace("kind='tired_foreground_palette_alias' if tired", "kind='referee_font_pixels' if matched==13 and 136<=y<184 else 'tired_foreground_palette_alias' if tired")
    replace('stable_foreground=True,','fixed_background_edge=True,stable_foreground=True,')
    replace('    for path,h in bindings.items():assert',
        "    bind(ROOT/'tools/test_native_edge_fight_pixels.py')\n    for path,h in bindings.items():assert")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))


if __name__=='__main__':main()
