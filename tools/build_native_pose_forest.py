#!/usr/bin/env python3
"""Repack native descriptor forests without moving any existing pixel record.

Inputs are complete allocated 128K component images. Logical pose IDs remain
unchanged, but parent IDs may follow children. The native decoder must support
this bounded general forest before these images can be used. No frontend or
cartridge is produced here.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from native_pose_delta import restore as restore_previous
from native_pose_forest import optimize,restore
from pose_codec import pack

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    previous=json.loads(read(a.layouts/'validation.json'));assert previous['passed'] and previous['pose_deltas']
    cases=[]
    for match in range(14):
        original=read(a.layouts/f'fight-{match:02}.bin');case=json.loads(read(a.layouts/f'fight-{match:02}.json'))
        assert len(original)==131072 and hashlib.sha256(original).hexdigest()==case['sha256']==previous['cases'][match]['sha256']
        image=bytearray(original);count,height=struct.unpack_from('<HB',image,32768+10);base=struct.unpack_from('<I',image,32768+32)[0]
        programs=[]
        for pose in range(count):
            offset,token=struct.unpack_from('<HH',image,32768+320+pose*4);parent=token>>9
            programs.append(dict(parent=parent-1 if parent else None,program=bytes(image[base+offset:base+offset+(token&511)])))
        commands=restore_previous(programs,height);full=[]
        for raw in commands:
            coded=bytearray()
            for channel in range(3):
                plane=raw[channel::3];coded+=pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane)))
            full.append(bytes(coded))
        chosen=optimize(commands,full);assert restore(chosen,height)==commands
        old_size=sum(len(p['program']) for p in programs);new_size=sum(len(p['program']) for p in chosen)
        assert new_size<=old_size,(match,old_size,new_size)
        directory=bytearray();data=bytearray()
        for item in chosen:
            parent=0 if item['parent'] is None else item['parent']+1
            directory+=struct.pack('<HH',len(data),len(item['program'])|(parent<<9));data+=item['program']
        region=next(r for r in case['regions'] if r['name']=='opponent_pose_descriptors')
        assert region['address']==base and region['bytes']==old_size
        image[32768:32772]=b'PNF0';image[32768+320:32768+320+len(directory)]=directory
        image[base:base+old_size]=data+bytes(old_size-new_size)
        allowed=set(range(32768,32772))|set(range(33088,33088+len(directory)))|set(range(base,base+old_size))
        assert all(i in allowed for i,(x,y) in enumerate(zip(original,image)) if x!=y),'Changed existing pixels/other assets'
        region['bytes']=new_size;case['free_bytes']+=old_size-new_size;case['sha256']=hashlib.sha256(image).hexdigest()
        case.update(pose_forest=True,previous_descriptor_bytes=old_size,descriptor_bytes=new_size,
            forward_parent_edges=sum(p['parent'] is not None and p['parent']>i for i,p in enumerate(chosen)))
        (out/f'fight-{match:02}.bin').write_bytes(image);(out/f'fight-{match:02}.json').write_text(json.dumps(case,indent=2)+'\n')
        rows=a.layouts/f'rows-{match:02}.json'
        if rows.exists():(out/rows.name).write_bytes(read(rows))
        cases.append(case);print('Optimized native descriptor forest',match,old_size,'->',new_size,'free',case['free_bytes'],flush=True)
    for path in (Path(__file__),ROOT/'tools/native_pose_forest.py',ROOT/'tools/native_pose_patch.py',ROOT/'tools/native_pose_delta.py',ROOT/'tools/pose_codec.py'):read(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        known_resources_allocated=True,pose_deltas=True,pose_forest=True,capacity=131072,
        logical_pose_ids_unchanged=True,pixel_records_and_other_assets_unchanged=True,maximum_ancestry=3,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),
        total_descriptor_bytes_saved=sum(c['previous_descriptor_bytes']-c['descriptor_bytes'] for c in cases),
        cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS native forests; minimum free',report['minimum_free_bytes'],flush=True)


if __name__=='__main__':main()
