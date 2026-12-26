#!/usr/bin/env python3
"""Exact captured-input repeat potential for two alternating command buffers."""
import hashlib,json,struct,zlib
from pathlib import Path
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-field-reuse-potential-v106.json';output.write_text('{"passed":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    capture=json.loads(bind(ROOT/'build/native-roster-display-v54/validation.json'));assert capture['passed'] and capture['original_ROM_executed']
    rows=json.loads(bind(ROOT/'build/native-display-reuse-v103/validation.json'));assert rows['passed'] and rows['all_rows_resolved']
    for report in (capture,rows):
        for path,h in report['source_bindings'].items():bind(path,h)
    positions=shadow_addresses();cases=[];digest=hashlib.sha256();total=hits=one_step=0
    for c in capture['cases']:
        snaps=unpack(ROOT/'build/native-roster-display-v54'/c['snapshot_file']);bind(ROOT/'build/native-roster-display-v54'/c['snapshot_file'],c['sha256'])
        keys=[s[2048:2304]+bytes(s[p-8192] for p in positions)+s[2304:] for s in snaps]
        raw=zlib.decompress(bind(ROOT/f"build/native-display-reuse-v103/m{c['match']:02}-{c['profile']}.rows.z"));magic,n,colors,height=struct.unpack_from('<4sHHH',raw);assert (magic,n,colors,height)==(b'RU01',len(snaps),2,144)
        def semantic(index):return raw[10+index*2*144*11:10+(index+1)*2*144*11]
        saved=[None,None];local_hits=local_one=0;previous=None
        for i,index in enumerate(c['fields']):
            buffer=i&1;prior=saved[buffer];hit=prior is not None and keys[index]==keys[prior]
            if hit:assert semantic(index)==semantic(prior);local_hits+=1
            local_one+=previous is not None and keys[index]==keys[previous]
            saved[buffer]=index;previous=index;digest.update(bytes((c['match'],buffer,hit))+hashlib.sha256(keys[index]).digest())
        count=len(c['fields']);total+=count;hits+=local_hits;one_step+=local_one
        cases.append(dict(match=c['match'],profile=c['profile'],fields=count,alternating_buffer_input_hits=local_hits,consecutive_input_repeats=local_one))
    assert one_step==9068 and total==14336
    for path in (Path(__file__),ROOT/'tools/capture_native_display.py',ROOT/'tools/build_native_tile_storage.py'):bind(path)
    result=dict(passed=True,audit_only=True,ship_eligible=False,original_ROM_captured_inputs=True,fresh_ROM_execution=False,actual_renderer_reuse_executed=False,
        fixed_color_generation_and_clear_policy_assumed=True,source_leases_or_window_not_proved_here=True,fields=total,alternating_buffer_input_hits=hits,consecutive_input_repeats=one_step,
        cases=cases,result_sha256=digest.hexdigest(),source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('AUDIT alternating-buffer input reuse',hits,'/',total,'consecutive',one_step,flush=True)
if __name__=='__main__':main()
