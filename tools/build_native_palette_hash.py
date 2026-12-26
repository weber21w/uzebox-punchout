#!/usr/bin/env python3
"""Assign fixed RGB codes directly to 64-displacement hash slots (PH48).

Three 32-byte fingerprint bitplanes preserve semantic normal/tired identity.
The output is a preloaded 204-byte main-thread table, not an allocated image.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct


def assign(keys, seed):
    rng = random.Random(seed)
    for attempt in range(4096):
        multiplier = rng.randrange(1,4096,2)
        buckets = [[] for _ in range(64)]
        for key in keys:
            value = (key*multiplier)&4095
            buckets[value>>6].append((value&255,key))
        used = {240,241}
        order = list(range(64))
        rng.shuffle(order)
        order.sort(key=lambda index:-len(buckets[index]))
        displacement = bytearray(64)
        mapping = {}
        for index in order:
            if not buckets[index]:
                continue
            shifts = list(range(256))
            rng.shuffle(shifts)
            for shift in shifts:
                slots = {(value+shift)&255 for value,key in buckets[index]}
                if len(slots)==len(buckets[index]) and not slots&used:
                    break
            else:
                break
            used |= slots
            displacement[index] = shift
            mapping.update((key,(value+shift)&255) for value,key in buckets[index])
        else:
            assert len(mapping)==len(keys)
            return multiplier,displacement,mapping,attempt+1
    raise ValueError('No hash assignment; retain the existing renderer')


def fingerprints(colors):
    neighbors = [set() for _ in colors]
    for i,a in enumerate(colors):
        for j,b in enumerate(colors[:i]):
            if a[0]==b[0] or a[1]==b[1]:
                neighbors[i].add(j)
                neighbors[j].add(i)
    bits = {}
    for start in range(len(colors)):
        if start in bits:
            continue
        bits[start]=0
        pending=[start]
        while pending:
            i=pending.pop()
            for j in neighbors[i]:
                if j in bits:
                    assert bits[i]!=bits[j], 'More than two semantic colors alias in one mode'
                else:
                    bits[j]=bits[i]^1
                    pending.append(j)
    for mode in (0,1):
        assert len({(c[mode],bits[i]) for i,c in enumerate(colors)})==len(colors)
    return sum(value<<index for index,value in bits.items())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes()
        bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest()
        return raw
    source=json.loads(bind(a.source/'validation.json'))
    assert source['passed']
    for path,digest in source['source_bindings'].items():
        assert hashlib.sha256(bind(Path(path))).hexdigest()==digest,path
    cases=[]
    for case in source['cases']:
        match=case['match']
        old=json.loads(bind(a.source/f'palette-{match:02}.json'))
        colors=[tuple(c) for c in old['colors']]
        assert 1<=len(colors)<=16
        ids={color:i for i,color in enumerate(colors)}
        keys=[sum(ids[tuple(color)]<<(4*k) for k,color in enumerate(triple)) for triple in old['fixed_triplets']]
        multiplier,disp,mapping,attempts=assign(keys,0x4694800+match)
        flags=fingerprints(colors)
        blank=keys[0]
        inverse=[blank]*256
        for key,code in mapping.items():
            inverse[code]=key
        tags=bytearray(96)
        for code,key in enumerate(inverse):
            for k in range(3):
                if flags & (1<<((key>>(4*k))&15)):
                    tags[k*32+(code>>3)] |= 1<<(code&7)
        blob=struct.pack('<4sHHB3x',b'PH48',multiplier,flags,len(colors))+disp+tags
        blob+=bytes(c[0] for c in colors).ljust(16,b'\0')+bytes(c[1] for c in colors).ljust(16,b'\0')
        assert len(blob)==204
        for mode in (0,1):
            rgb=bytes(colors[(key>>(4*k))&15][mode] for k in range(3) for key in inverse)
            path=a.output/f'rgb-{match:02}-{mode}.bin'
            path.write_bytes(rgb)
            bind(path)
        path=a.output/f'palette-{match:02}.bin'
        path.write_bytes(blob)
        bind(path)
        path=a.output/f'palette-{match:02}.json'
        path.write_text(json.dumps(dict(colors=colors,mapping=mapping,inverse=inverse,blank_key=blank))+'\n')
        bind(path)
        item=dict(match=match,fixed_triplets=len(keys),table_bytes=len(blob),
                  fingerprint_flags=flags,multiplier=multiplier,attempts=attempts,
                  private_slots_excluded=True)
        cases.append(item)
        print(item,flush=True)
    bind(Path(__file__))
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
                allocated=False,format='PH48',cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
