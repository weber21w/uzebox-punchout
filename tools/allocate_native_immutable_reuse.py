#!/usr/bin/env python3
"""Version the existing1664B CF reservation for immutable input/dirty reuse."""
import argparse,hashlib,json,struct
from pathlib import Path
from allocate_native_row_memo import crc16
ROOT=Path(__file__).resolve().parents[1]
def directory(m,at):
    r=bytearray(b'IF01'+bytes((m,2,1,0))+at.to_bytes(3,'little')+struct.pack('<HHB',1664,832,1))
    r+=bytes(v^255 for v in r[8:11])+struct.pack('<H',1664^65535);return bytes(r+struct.pack('<H',crc16(r))+b'\0')
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={};cases=[]
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or h==d,path
        assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    parent=ROOT/'build/native-immutable-allocated-v110';prior=json.loads(bind(parent/'validation.json'));assert prior['passed'] and prior['image_ABI']=='PN54'
    for path,h in prior['source_bindings'].items():bind(path,h)
    bases=[]
    for case in prior['cases']:
        m=case['match'];image=bytearray(bind(parent/f'fight-{m:02}.bin',case['sha256']));layout=json.loads(bind(parent/f'fight-{m:02}.json'));old=bytes(image);cache=layout['native_field_reuse'];at=cache['address'];base=cache['directory'];assert base==130464 and cache['bytes']==1664
        image[base:base+24]=directory(m,at)
        for slot in (at,at+832):image[slot:slot+832]=b'IF01'+bytes(828)
        allowed=set(range(base,base+24))|set(range(at,at+1664));assert len(image)==131072 and all(x==y or i in allowed for i,(x,y) in enumerate(zip(old,image)))
        assert not any('row_memo' in r['name'] for r in layout['regions'])
        layout['native_field_reuse']=dict(format='IF01',directory=base,address=at,bytes=1664,slots=2,slot_bytes=832,ready_offset=4,cfg_offset=5,cfg_bytes=32,OAM_offset=37,shadow_offset=293,input_sum_offset=504,field_offset=506,field_sum_offset=510,latch_offset=512,latch_bytes=30,initially_invalid=True)
        layout['sha256']=hashlib.sha256(image).hexdigest();bases.append(at)
        for suffix,raw in (('bin',bytes(image)),('json',(json.dumps(layout,indent=2)+'\n').encode())):
            path=out/f'fight-{m:02}.{suffix}';path.write_bytes(raw);bind(path)
        cases.append(dict(match=m,address=at,free_bytes=layout['free_bytes'],sha256=layout['sha256']))
    # Pair code and images explicitly: malformed cache pointers cannot target
    # another immutable asset even if their descriptor CRC was recomputed.
    data=b''.join(at.to_bytes(3,'little') for at in bases)
    source='''#include <uzebox.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#define DATA PROGMEM
#define GET(p) pgm_read_byte(p)
#else
#define DATA
#define GET(p) (*(p))
#endif
static const u8 bases[42] DATA={'''+','.join(map(str,data))+'''};
u32 PO_NativeImmutableReuse_Base(u8 m){if(m>13)return 131072UL;const u8 *p=bases+(u16)m*3;return GET(p)|((u16)GET(p+1)<<8)|((u32)GET(p+2)<<16);}
'''
    path=out/'NativeImmutableReuseBases.c';path.write_text(source);bind(path)
    for path in (Path(__file__),ROOT/'tools/allocate_native_row_memo.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,ship_eligible=False,capacity=131072,image_ABI='PN54',reuse_format='IF01',profiles=14,new_allocated_bytes=0,row_memo_region_present=False,minimum_free_bytes=min(c['free_bytes'] for c in cases),all_other_bytes_and_regions_unchanged=True,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('ALLOCATED IF01',len(cases),'images, no new bytes; minfree',report['minimum_free_bytes'],flush=True)
if __name__=='__main__':main()
