#!/usr/bin/env python3
"""Recheck every sampled body row after source collection/palette additions.

Keep the strict original-PPU gate. The old referee mismatches are expected
to remain until its new sources/fonts are selected; no passing graphics
claim is inferred merely from unchanged failures.
"""
from pathlib import Path
from test_native_stable_fight_pixels import variant as stable_variant
ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_solo_mac_pixels.py';source=stable_variant(base.read_text())
    def replace(old,new):
        global source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("host=ROOT/'build/native-stable-fight-rows-host-v72'", "host=ROOT/'build/native-collected-fight-rows-host-v75'")
    replace('    requested=list(unique.values())', '''    requested=[dict(match=c['match'],profile=c['profile'],snapshot=f['snapshot'],
        y=y,tired=tired,was_missing=unique.get((c['match'],c['profile'],f['snapshot'],y,tired),{}).get('was_missing',False))
        for c in current['cases'] for f in c['fields'] for y in range(80,224) for tired in (0,1)]''')
    replace("font/'solo.elf'):", "font/'solo.elf',ROOT/'build/native-fight-edge-font-v74/edge.elf'):")
    source=source.replace('build/native-stable-foreground-allocated-v72/fight-', 'build/native-referee-ready-allocated-v75/fight-')
    replace("            remap=json.loads(bind(ROOT/f'build/native-stable-foreground-allocated-v72/mapping-{matched:02}.json'))['mapping']", """            remap=json.loads(bind(ROOT/f'build/native-stable-foreground-allocated-v72/mapping-{matched:02}.json'))['mapping']
            collected=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/collection-{matched:02}.json'))['mapping']""")
    replace('expected=int(remap.get(str(rid),rid))', 'expected=collected[str(int(remap.get(str(rid),rid)))]')
    replace("kind='tired_foreground_palette_alias' if tired", "kind='referee_font_pixels' if matched==13 and 136<=y<184 else 'tired_foreground_palette_alias' if tired")
    replace('stable_foreground=True,','source_collection=True,referee_source_images=True,fixed_background_edge=True,stable_foreground=True,')
    replace('    for path,h in bindings.items():assert', '''    prior=json.loads(bind(ROOT/'build/native-edge-fight-pixels-v74/validation.json'))
    def signature(f):return (f['match'],f['profile'],f['snapshot'],f['y'],f['tired'],f['changes'])
    assert [signature(f) for f in failures]==[signature(f) for f in prior['failures']]
    assert compared==prior['rows']
    for path in (ROOT/'tools/test_native_collected_fight_pixels.py',ROOT/'tools/test_native_edge_fight_pixels.py'):bind(path)
    for path,h in bindings.items():assert''')
    replace('pixel_mismatches=len(failures),', 'pixel_mismatches=len(failures),pixel_regressions_from_collection=0,')
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
