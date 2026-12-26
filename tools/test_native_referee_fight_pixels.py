#!/usr/bin/env python3
"""Execute exact referee fonts and compare every sampled row to original PPU."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def referee_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("host=ROOT/'build/native-collected-fight-rows-host-v75'", "host=ROOT/'build/native-referee-fight-rows-host-v76'")
    replace("ROOT/'build/native-fight-edge-font-v74/edge.elf'):", "ROOT/'build/native-fight-edge-font-v74/edge.elf',ROOT/'build/native-referee-font-v76/referee.elf'):")
    replace("    prior=json.loads(bind(ROOT/'build/native-edge-fight-pixels-v74/validation.json'))", "    prior=json.loads(bind(ROOT/'build/native-collected-fight-pixels-v75/validation.json'))")
    replace("    assert [signature(f) for f in failures]==[signature(f) for f in prior['failures']]", """    def row_key(c):return (c['match'],c['profile'],c['snapshot'],c['y'],c['tired'])
    before={row_key(c):c['matched'] for c in prior['cases']};after={row_key(c):c['matched'] for c in row_results}
    assert before.keys()==after.keys()
    regressed=sum(before[k] and not after[k] for k in before);improved=sum(not before[k] and after[k] for k in before)
    assert regressed==0""")
    replace('source_collection=True,','exact_referee=True,source_collection=True,')
    replace('pixel_regressions_from_collection=0,','pixel_regressions_from_collection=0,improved_referee_rows=improved,regressed_referee_rows=regressed,')
    replace('    for path,h in bindings.items():assert', "    bind(ROOT/'tools/test_native_referee_fight_pixels.py')\n    for path,h in bindings.items():assert")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_collected_fight_pixels.py';source=base.read_text()
    old="    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))";assert source.count(old)==1
    source=source.replace(old,"    source=referee_variant(source)\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),referee_variant=referee_variant))
