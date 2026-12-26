#!/usr/bin/env python3
"""Repack named legacy tables referenced by a byte-identical native link.

The linker aliases preserve relocations through LTO and garbage collection.
This storage component retains every resident byte of every referenced array,
including unexercised paths. It does not prove absence of unrelated numeric
table roots, integrate an allocator, or establish whole-campaign read coverage.
"""
import argparse
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path
from avr_tools import tool
from probe_128k_round_buffers import resource
from probe_128k_handoff_stream import table_ranges

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trace',type=Path,required=True)
    p.add_argument('--baseline',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(read(a.trace/'budget.json'));assert manifest['legacy_table_reference_trace']
    assert read(a.trace/'Playable.bin')==read(a.baseline/'Playable.bin'),'Tracing changed executable bytes'
    read(a.trace/'Playable.elf');aliases=json.loads(read(a.trace/'table-aliases.json'))
    records=json.loads(read(ROOT/'default/playable/table_records.json'))['symbols']
    assert {v['name'] for v in aliases.values()}==set(records),'An original array was not traced'
    for item in aliases.values():assert records[item['name']]==[item['address'],item['size']]
    relocs=subprocess.check_output([tool('avr-readelf'),'-rW',str(a.trace/'Playable.elf')],text=True)
    (out/'relocations.txt').write_text(relocs)
    live=set(re.findall(r'\bpo_table_ref_\w+',relocs));assert live and live<=aliases.keys()
    cartridge=read(ROOT/'default/PUNCHOUT.UZE');read(Path(__file__))
    for path in (ROOT/'tools/measure_native_mac_avr.py',ROOT/'tools/probe_128k_handoff_stream.py'):read(path)
    cases=[]
    for match in range(14):
        fight=resource(cartridge,match);original={}
        for lo,hi,at in table_ranges(fight):
            for i,value in enumerate(fight[at:at+hi-lo],lo):
                assert i not in original or original[i]==value
                original[i]=value
        keep={v for alias in live for v in range(aliases[alias]['address'],aliases[alias]['address']+aliases[alias]['size']) if v in original}
        spans=[]
        for address in sorted(keep):
            if spans and spans[-1][1]==address:spans[-1][1]+=1
            else:spans.append([address,address+1])
        directory_size=(len(spans)+1)*6;blob=bytearray(directory_size);segments=[]
        for index,(lo,hi) in enumerate(spans):
            blob+=bytes((-len(blob))%8);offset=len(blob)
            blob+=bytes(original[v] for v in range(lo,hi))
            struct.pack_into('<HHH',blob,index*6,lo,hi,offset//8)
            segments.append(dict(lo=lo,hi=hi,offset=offset,bytes=hi-lo))
        def lookup(address):
            for index in range(len(spans)):
                lo,hi,page=struct.unpack_from('<HHH',blob,index*6)
                if lo<=address<hi:return blob[page*8+address-lo]
            return None
        for address,value in original.items():
            assert lookup(address)==(value if address in keep else None)
        old=json.loads(read(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.json'))
        previous=next(r['bytes'] for r in old['regions'] if r['name']=='vm_tables')
        file=out/f'tables-{match:02}.bin';file.write_bytes(blob)
        cases.append(dict(match=match,old_allocated_bytes=previous,old_table_bytes=len(original),
            kept_bytes=len(keep),dropped_bytes=len(original)-len(keep),segments=segments,
            compact_region_bytes=len(blob),storage_saved=previous-len(blob),
            virtual_byte_checks=len(original),sha256=hashlib.sha256(blob).hexdigest()))
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(passed=True,status='complete',runtime_integrated=False,ship_eligible=False,
        executable_byte_identical=True,all_original_arrays_traced=True,
        array_count=len(aliases),referenced_arrays=len(live),
        referenced_array_names=sorted(aliases[n]['name'] for n in live),
        nonsymbolic_table_roots_audited=False,whole_campaign_readset_verified=False,
        physical_directory_relocated=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(passed=True,arrays=len(aliases),referenced=len(live),
        cases=[{k:c[k] for k in ('match','compact_region_bytes','storage_saved')} for c in cases]),indent=2))


if __name__=='__main__':main()
