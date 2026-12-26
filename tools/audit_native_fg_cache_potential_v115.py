#!/usr/bin/env python3
"""Bound the opportunity for small foreground-vector caches on ROM captures.

This is a host trace audit, not an implemented cache or a speed measurement.
It deliberately assumes ideal slot selection and audits full foreground query
streams on non-identical fields; partial rendering may issue fewer queries.
"""
import hashlib,json
from collections import Counter,OrderedDict
from pathlib import Path
from capture_native_display import unpack,metadata
from build_native_tile_storage import shadow_addresses
from native_row_inputs import foreground_key
from native_foreground import normalize
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/'build/native-fg-cache-potential-v115.json';bindings={}
    out.write_text('{"passed":false,"audit_only":true,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or h==d,path
        bindings[str(path)]=d;return raw
    capture=json.loads(bind(ROOT/'build/native-roster-display-v54/validation.json'));assert capture['passed'] and capture['original_ROM_executed']
    positions=shadow_addresses();results=[];totals=Counter();seed_hash=hashlib.sha256()
    for case in capture['cases']:
        snapshots=unpack(ROOT/'build/native-roster-display-v54'/case['snapshot_file']);bind(ROOT/'build/native-roster-display-v54'/case['snapshot_file'],case['sha256'])
        streams=[];keys=[]
        for s in snapshots:
            m=metadata(s);oam=s[2048:2304];events={80,224}
            for i in range(3,64):
                y,t,a,x=oam[i*4:i*4+4]
                if not 8<x<240 or y==255:continue
                for dy in (1,9,17) if m['height_shadow']==16 else (1,9):
                    if 80<=y+dy<224:events.add(y+dy)
            queries=[]
            for y,end in zip(sorted(events),sorted(events)[1:]):
                raw=foreground_key(oam,m['height_shadow'],m['low_fe'],m['high_fe'],y)
                if not raw:continue
                anchor,phase,key=normalize(raw);queries.append((bytes((anchor,phase))+key,end-y))
            streams.append(queries);keys.append(oam+bytes(s[p-8192] for p in positions)+s[2336:])
        per=[]
        for canonical in (False,True):
            for slots in (4,6,16,32):
                cache=OrderedDict();buffers=[None,None];counts=Counter()
                for field,index in enumerate(case['fields']):
                    b=field&1;hit=buffers[b] is not None and keys[index]==keys[buffers[b]];buffers[b]=index
                    if hit:counts['identical_fields']+=1;continue
                    counts['changed_fields']+=1
                    for full,nrows in streams[index]:
                        key=full[2:] if canonical else full
                        counts['queries']+=1;counts['queried_rows']+=nrows
                        if len(key)>32:counts['too_large']+=1;continue
                        if key in cache:
                            counts['hits']+=1;counts['hit_rows']+=nrows;cache.move_to_end(key)
                        else:
                            counts['misses']+=1;cache[key]=1
                            if len(cache)>slots:cache.popitem(last=False)
                        counts['key_bytes']+=len(key)
                per.append(dict(canonical=canonical,slots=slots,bytes=slots*64,counts=dict(counts)))
                for k,v in counts.items():totals[f'{int(canonical)}-{slots}-{k}']+=v
        results.append(dict(match=case['match'],profile=case['profile'],candidates=per));seed_hash.update(case['snapshot_file'].encode()+bytes.fromhex(case['sha256']))
    profile=json.loads(bind(ROOT/'build/native-adaptive-batch-live-gcc16-v114/validation.json'));assert profile['passed']
    c=next(c for c in profile['fields'] if c['match']==11 and c['buffer']==c['wide']==0);u=next(u for u in c['reuse'] if u['label']=='native-snapshot-47');p=u['instruction_profile']
    measured=dict(prepare_clocks=u['prepare_clocks'],lookup_and_decode_CPU=p['PO_NativeForegroundVector_Find']+p['PO_NativeForegroundFixed_Decode'],remaining_gap=u['prepare_clocks']-124439.67)
    for path in (Path(__file__),ROOT/'tools/capture_native_display.py',ROOT/'tools/native_foreground.py',ROOT/'tools/native_row_inputs.py',ROOT/'tools/build_native_tile_storage.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,audit_only=True,ship_eligible=False,original_ROM_captured_inputs=True,fresh_ROM_execution=False,actual_cache_implemented=False,ideal_LRU_assumed=True,full_query_streams_on_changed_fields=True,maximum_key_bytes=32,total=dict(totals),cases=results,measured_reference=measured,capture_identity=seed_hash.hexdigest(),source_bindings=bindings)
    out.write_text(json.dumps(result,indent=2)+'\n');print('PASS foreground cache potential',dict(totals),'measured',measured,flush=True)
if __name__=='__main__':main()
