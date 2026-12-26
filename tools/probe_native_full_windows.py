#!/usr/bin/env python3
"""Check exact 22-byte masked reads from every resident TR47 literal span.

This is a data/protocol prerequisite only. It does not implement a raster,
remove cache allocations, or establish scanline/field timing.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from pack_native_packet_rows import restore
from test_native_direct_hybrid import window

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        bindings[str(path.resolve())]=h;return raw
    previous=json.loads(bind(a.layouts/'validation.json'));assert previous['passed']
    for path,h in previous['source_bindings'].items():bind(Path(path),h)
    cases=[]
    for c in previous['cases']:
        match=c['match'];image=bind(a.layouts/f'fight-{match:02}.bin',c['sha256'])
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));packet_info=layout['packed_records']
        assert len(packet_info['segments'])==1
        part=packet_info['segments'][0];base=part['address'];packet=image[base:base+part['bytes']]
        rows=struct.unpack_from('<H',packet,4)[0];pool=12+3*rows;minimum=131072;maximum=0;zero=layout['native_source_cache']['zero']
        for rid in range(rows):
            offset,code=struct.unpack_from('<HB',packet,12+rid*3);prefix,n=window(code)
            at=base+pool+offset-prefix if n else zero
            assert 0<=at and at+22<=131072 and (at&65535)+22<=65536
            raw=image[at:at+22]
            masked=bytes(v if prefix<=i<prefix+n else 0 for i,v in enumerate(raw))
            assert masked==restore(packet,rid),(match,rid,at,prefix,n)
            minimum=min(minimum,at&65535);maximum=max(maximum,(at&65535)+22)
        item=dict(match=match,records=rows,minimum_bank_offset=minimum,maximum_bank_end=maximum,
                  all_22byte_masked_windows_exact=True);cases.append(item);print('PASS full source windows',item,flush=True)
    for path in (Path(__file__),ROOT/'tools/pack_native_packet_rows.py',ROOT/'tools/test_native_direct_hybrid.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        exact_records=sum(c['records'] for c in cases),profiles=14,all_22byte_masked_windows_bank_contained=True,
        only_literal_window_pixels_used=True,new_raster_implemented=False,cache_removal_implemented=False,
        scanline_and_field_timing_verified=False,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
