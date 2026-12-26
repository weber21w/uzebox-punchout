#!/usr/bin/env python3
"""Traverse six clipped referee fields and interrupt their continuation PCs."""
from pathlib import Path
from test_native_traversal_instruction_faults import variant as fault_variant

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=fault_variant(source)
    begin=source.index('    selected=[]\n')
    end=source.index('    lib=C.CDLL',begin)
    source=source[:begin]+'''    referee=ROOT/'build/native-referee-font-v76'
    choices={(c['class_id'],c['fine']):c for c in json.loads(bind(referee/'choices.json'))}
    extra=ROOT/'build/native-referee-all-displays-host-v76'
    report(extra/'validation.json')
    clips={}
    for fixture in json.loads(bind(extra/'fixtures.json')):
        if fixture['output'] is None:continue
        key=bytes.fromhex(fixture['key'])
        choice=choices.get((int.from_bytes(key[2:4],'little'),key[4]))
        if not choice or choice['spi']:continue
        skipped=int.from_bytes(bytes.fromhex(fixture['output'])[6:8],'little')-choice['value']
        if 1<=skipped<=35:clips.setdefault((min(skipped,3),fixture['tired']),fixture)
    assert len(clips)==6
    selected=[clips[key] for key in sorted(clips)]
'''+source[end:]
    old='f\'m{match:02}-t{case["tired"]}.rows\''
    assert source.count(old)==1
    source=source.replace(old,'f\'c{len(cases):02}-m{match:02}-t{case["tired"]}.rows\'')
    old='    for path,digest in bindings.items():assert'
    assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_traversal_referee_fields.py')\n"+old)
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_traversal_visit_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
