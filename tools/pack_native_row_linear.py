#!/usr/bin/env python3
"""Remove the unnecessary LZ block layer while retaining every NR44 operand.

NR45 stores the same logical predictive programs directly after its20B header.
This trades a small amount of recovered SPI space for lower CPU/flash cost.
"""
import argparse,hashlib,json,struct
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True);(a.output/'validation.json').write_text('{"passed":false}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    report=json.loads(bind(a.source/'validation.json'));assert report['passed'] and report['format']=='NR44' and report['layout_version']==1
    for path,digest in report['source_bindings'].items():assert hashlib.sha256(bind(Path(path))).hexdigest()==digest
    cases=[]
    for old in report['cases']:
        match=old['match'];logical=bind(a.source/f'logical-{match:02}.bin');header=bytearray(bind(a.source/f'lookup-{match:02}.bin')[:20])
        assert hashlib.sha256(logical).hexdigest()==old['logical_sha256']
        header[:4]=b'NR45';header[5]=0;struct.pack_into('<HH',header,10,0,20)
        raw=bytes(header)+logical
        (a.output/f'lookup-{match:02}.bin').write_bytes(raw);(a.output/f'logical-{match:02}.bin').write_bytes(logical)
        case=dict(match=match,logical_bytes=len(logical),packed_bytes=len(raw),previous_packed_bytes=old['packed_bytes'],
                  added_bytes=len(raw)-old['packed_bytes'],sha256=hashlib.sha256(raw).hexdigest(),logical_sha256=old['logical_sha256'])
        cases.append(case);print('Linear predictive lookup',match,old['packed_bytes'],'->',len(raw),flush=True)
    bind(Path(__file__))
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    result=dict(passed=True,format='NR45',layout_version=1,component_only=True,runtime_integrated=False,ship_eligible=False,
                logical_operand_bytes_identical=True,block_compression=False,chunk_shift=4,reader_cache_bytes=16,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
