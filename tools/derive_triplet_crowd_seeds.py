"""Merge observed crowd misses into lossless asset-cache hints."""
import argparse,hashlib,json,shutil,struct
from pathlib import Path
from probe_128k_round_buffers import ROOT,resource

SPEC=ROOT/'src/triplet_crowd_seed_keys.json'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('captures',type=Path,nargs='+');args=p.parse_args()
    native=(ROOT/'default/PUNCHOUT.UZE').read_bytes();native_sha=hashlib.sha256(native).hexdigest()
    old=json.loads(SPEC.read_text()) if SPEC.exists() else dict(matches={'11':[[v,31,0] for v in (0,1,2,3,33)]},captures=[])
    keys={int(k):{tuple(v) for v in values} for k,values in old['matches'].items()};captures=old['captures'][:];skipped=[]
    archive=ROOT/'build/triplet-crowd-seed-captures';archive.mkdir(exist_ok=True)
    for path in args.captures:
        raw=path.read_bytes();sha=hashlib.sha256(raw).hexdigest();saved=archive/(sha+'.json')
        if not saved.exists():saved.write_bytes(raw)
        entry=dict(path=str(saved.relative_to(ROOT)),sha256=sha)
        if entry not in captures:captures.append(entry)
        report=json.loads(raw);assert report['capture_complete'] and report['capacity']==131072 and not report['ram_injection']
        for case in report['cases']:
            match=case['match'];fight=resource(native,match);crowd=resource(native,96+match)
            poses=struct.unpack_from('<H',fight,10)[0]
            for event in case['events']:
                pose,top,x=(event[k] for k in ('pose','top','x'));assert 0<=pose<poses and -128<=top<128
                first,last=crowd[64+pose*2:66+pose*2]
                if first>=last or top+first>=80 or top+last<=48:
                    skipped.append(dict(match=match,pose=pose,top=top,x=x,reason='no crowd intersection'));continue
                keys.setdefault(match,set()).add((pose,top,x))
    assert all(len(values)<=16 for values in keys.values()),{k:len(v) for k,v in keys.items()}
    report=dict(description='Lossless crowd acceleration hints; game logic and all fallback poses remain unchanged.',
        source_cartridge_sha256=native_sha,captures=captures,
        matches={str(k):[list(v) for v in sorted(values)] for k,values in sorted(keys.items())},skipped=skipped)
    SPEC.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(entries=sum(len(v) for v in keys.values()),counts={k:len(v) for k,v in keys.items()},skipped=skipped),indent=2))


if __name__=='__main__':main()
