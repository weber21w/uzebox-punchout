#!/usr/bin/env python3
"""Inventory exact OAM ROM-data reads missing from the selected PN45 images.

Replays saved executed-ROM fixtures through actual C with a tracing callback.
This is observed coverage, not an assertion that all future table reads fit.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct

from extract_chr_graphics import read_ines
from test_native_oam_host import Shadow

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fixtures',type=Path,required=True)
    p.add_argument('--additional-fixtures',type=Path,action='append',default=[])
    p.add_argument('--layouts',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(bind(a.fixtures/'validation.json'))
    assert manifest['passed'] and not manifest['packed_RAM']
    for path,digest in manifest['source_bindings'].items():
        assert hashlib.sha256(bind(Path(path))).hexdigest()==digest,path
    sources=[]
    for folder in [a.fixtures,*a.additional_fixtures]:
        source=json.loads(bind(folder/'validation.json'))
        assert source['passed']
        for path,digest in source['source_bindings'].items():
            assert hashlib.sha256(bind(Path(path))).hexdigest()==digest,path
        sources.append(dict(folder=str(folder),records=bind(folder/'fixtures.bin'),
            index=json.loads(bind(folder/'fixtures.json')),reads=0))
    rom=read_ines(ROOT/'assets/punchout.nes')
    lib=C.CDLL(str((a.fixtures/'oam.so').resolve()))
    Read=C.CFUNCTYPE(C.c_ubyte,C.c_void_p,C.c_ubyte,C.c_uint16)
    update=lib.PO_NativeOAM_Update
    update.argtypes=[C.c_void_p,C.c_uint16,C.c_void_p,C.c_void_p,Read]
    update.restype=C.c_ubyte
    seen=set();read_count=0
    def reader(context,bank,address):
        nonlocal read_count
        seen.add((bank,address));read_count+=1
        assert address>=0x8000
        offset=13*8192+address-0xa000 if address>=0xa000 else (bank&15)*8192+address-0x8000
        return rom.prg[offset]
    callback=Read(reader)
    cases=[]
    for match in range(14):
        seen.clear()
        for source in sources:
            start_reads=read_count
            records=source['records']
            for item in source['index']:
                if item['match']!=match:continue
                at=item['offset'];before=records[at:at+2048];want=records[at+2048:at+4096]
                shadow=Shadow(lib,before)
                assert update(C.byref(shadow.ram,1),2048,C.byref(shadow.oam,1),None,callback)==0
                shadow.check(want,(match,item['field']))
            source['reads']+=read_count-start_reads
        image=bind(a.layouts/f'fight-{match:02}.bin')
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(image).hexdigest()==layout['sha256']
        map_at=struct.unpack_from('<I',image,layout['fixed_addresses']['extra']+321)[0]
        missing=set();covered=set();unsupported=set()
        for bank,address in seen:
            if address>=0xc000:
                unsupported.add(address);continue
            virtual=address+0x4000 if address>=0xa000 else address
            page=struct.unpack_from('<H',image,map_at+((virtual>>8)-0x80)*2)[0]
            if page==65535:
                missing.add(virtual&0xff00)
            else:
                assert page<512
                source=13*8192+address-0xa000 if address>=0xa000 else (bank&15)*8192+address-0x8000
                assert image[page*256+(virtual&255)]==rom.prg[source],(match,hex(address),'Wrong existing ROM byte')
                covered.add(virtual&0xff00)
        path=a.output/f'reads-{match:02}.json'
        path.write_text(json.dumps([dict(bank=bank,address=address) for bank,address in sorted(seen)])+'\n')
        bind(path)
        item=dict(match=match,unique_ROM_data_bytes=len(seen),
                  covered_virtual_pages=sorted(covered),missing_virtual_pages=sorted(missing),
                  missing_full_page_bytes=len(missing)*256,unsupported_fixed_addresses=sorted(unsupported),
                  current_free_bytes=layout['free_bytes'],
                  observed_reads_fit_without_replacing_regions=not unsupported and len(missing)*256<=layout['free_bytes'])
        cases.append(item)
        print(item,flush=True)
    assert sources[0]['reads']==manifest['ROM_data_reads'],(sources[0]['reads'],manifest['ROM_data_reads'])
    bind(Path(__file__))
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
                observed_fixture_coverage_only=True,new_data_allocated=False,
                ROM_data_reads=read_count,
                fixture_sources=[dict(folder=s['folder'],reads=s['reads']) for s in sources],
                cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
