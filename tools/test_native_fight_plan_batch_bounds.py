#!/usr/bin/env python3
"""Keep canaries at the configured command batch capacity, not just250 bytes."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py';source=base.read_text()
    for old in ('            staged_mem,staged_image=bytes(mem),bytes(bus.image)',
                '            candidate_image=bytes(bus.image);candidate_field=bytes(mem[FIELD:FIELD+4]);candidate_mem=bytes(mem)',
                '            assert bytes(mem[FIELD:FIELD+4])==candidate_field'):
        assert source.count(old)==1
        source=source.replace(old,"            assert mem[BATCH+args.capacity:BATCH+250]==b'\\xa5'*(250-args.capacity)\n"+old)
    old='    for path,digest in bindings.items():assert'
    assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_fight_plan_batch_bounds.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
