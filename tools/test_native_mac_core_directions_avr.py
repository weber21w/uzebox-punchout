#!/usr/bin/env python3
"""Replay deterministic staggered diagonals in actual packed gameplay loops."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'hold-guard','recovery'),default='defense'","'hold-guard','recovery','directions'),default='directions'")
    replace('    cases=[];matching=0', '''    def direction_inputs(seed,count):
        local=random.Random(seed);stream=bytearray()
        while len(stream)<count:
            side=local.choice((1,2));vertical=local.choice((4,8));lag=local.randrange(-4,5)
            stream.extend(bytes(local.randrange(2,13)))
            if lag:stream.extend(bytes((side if lag<0 else vertical,))*abs(lag))
            stream.extend(bytes((side|vertical,))*local.choice((1,2,3,8,12,24,40)))
            stream.extend(bytes((local.choice((side,vertical)),))*2)
            stream.extend(bytes((side|vertical,))*3)
            stream.extend(bytes(((side^3)|vertical,))*3)
            stream.extend(bytes(8))
            if local.randrange(3)==0:
                stream.extend(bytes((local.choice((64,128,16,72,136)),))*3)
                stream.extend(bytes(8))
        return bytes(stream[:count])
    cases=[];matching=0''')
    replace('            else:buttons=fuzz.inputs(args.profile,seed,args.frames)',
        "            elif args.profile=='directions':buttons=direction_inputs(seed,args.frames)\n            else:buttons=fuzz.inputs(args.profile,seed,args.frames)")
    replace('    for path,digest in bindings.items():', '''    bind(ROOT/'tools/test_native_mac_core_directions_avr.py')
    for case in cases:
        tag=f"m{case['match']:02}-{case['scenario']}-{case['profile']}"
        bind(args.output/(tag+'.entry'));bind(args.output/(tag+'.inputs'));bind(args.output/(tag+'.json'))
    for path,digest in bindings.items():''')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_mac_core_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
