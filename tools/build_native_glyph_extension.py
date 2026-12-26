#!/usr/bin/env python3
"""Append exact observed glyph classes while preserving all existing IDs."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_native_packed_layout import holes

ROOT=Path(__file__).resolve().parents[1]
VIRTUAL=0xda00


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('catalog','observations','layouts','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    observed=json.loads(bind(a.observations/'validation.json'));assert observed['passed'] and observed['original_ROM_displayed_state']
    # The observation is an immutable record of the old classifier. Its old
    # parser source is preserved separately after the shared-parser refactor.
    for path,digest in observed['source_bindings'].items():
        path=Path(path)
        if path==ROOT/'src/PunchOutNativeGlyph.c':path=ROOT/'build/native-glyph-baseline-v53/PunchOutNativeGlyph.c'
        bind(path,digest)
    old=json.loads(bind(a.catalog/'keys.json'));base=bind(a.catalog/'glyphs.bin')
    missing=json.loads(bind(a.observations/'missing-keys.json'))
    keys={bytes.fromhex(key) for key in missing};assert not keys&{bytes.fromhex(k) for k in old}
    assert len(old)+len(keys)<=512
    groups={}
    for key in keys:
        flags,bank,n=key[:3];assert bank<4 and 1<=n<=17
        packed=0 if flags&128 else (n+3)//4;assert len(key)==3+packed+n
        group=(flags&1)*8+bank*2+bool(flags&2);tile=key[3+packed]
        groups.setdefault(group,{}).setdefault(tile,[]).append(key)
    blob=bytearray(34);struct.pack_into('<H',blob,0,len(keys));ordered=[]
    for group,tiles in sorted(groups.items()):
        struct.pack_into('<H',blob,2+group*2,len(blob));lo,hi=min(tiles),max(tiles)
        n=(hi-lo+8)//8;mask=bytearray(n)
        for tile in tiles:mask[(tile-lo)//8]|=1<<((tile-lo)&7)
        prefix=[];rank=0
        for value in mask:prefix.append(rank);rank+=value.bit_count()
        blob+=bytes((lo,hi))+mask+bytes(prefix);entries=len(blob);blob+=bytes(4*len(tiles))
        for index,(tile,variants) in enumerate(sorted(tiles.items())):
            struct.pack_into('<HH',blob,entries+index*4,len(blob),len(old)+len(ordered)+1)
            blob.append(len(variants))
            for key in sorted(variants):
                flags,bank,n=key[:3];packed=0 if flags&128 else (n+3)//4
                ordered.append(key.hex());blob+=bytes((flags&0x8c,n))+key[3:3+packed]+key[4+packed:]
    assert len(blob)<=1536
    (out/'glyphs.bin').write_bytes(base);bind(out/'glyphs.bin')
    (out/'glyphs-extension.bin').write_bytes(blob);bind(out/'glyphs-extension.bin')
    (out/'keys.json').write_text(json.dumps(old+ordered)+'\n');bind(out/'keys.json')
    (out/'keys-extension.json').write_text(json.dumps(ordered)+'\n');bind(out/'keys-extension.json')
    manifest=json.loads(bind(a.layouts/'validation.json'));assert manifest['passed'] and manifest['image_ABI']=='PN52'
    for path,digest in manifest['source_bindings'].items():bind(Path(path),digest)
    cases=[];pages=(len(blob)+255)//256
    for case in manifest['cases']:
        match=case['match'];layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        raw=bind(a.layouts/f'fight-{match:02}.bin',case['sha256']);image=bytearray(raw)
        map_at=struct.unpack_from('<I',image,31232+321)[0];allowed=set();locations=[]
        # Prove the original catalog and every ID remain byte-identical.
        restored=b''.join(image[struct.unpack_from('<H',image,map_at+(0xd2+i-0x80)*2)[0]*256:]
            [:256] for i in range((len(base)+255)//256))
        assert restored[:len(base)]==base
        for index in range(pages):
            options=[]
            for lo,hi in holes(layout['regions']):
                at=(lo+255)&~255
                if at+256<=hi:options.append((hi-lo,at))
            assert options,('Extension page does not fit',match,index)
            _,at=min(options);data=blob[index*256:(index+1)*256].ljust(256,b'\0')
            image[at:at+256]=data;locations.append(at)
            layout['regions'].append(dict(name=f'native_glyph_extension_{index}',address=at,bytes=256))
            offset=map_at+(VIRTUAL//256+index-0x80)*2
            assert struct.unpack_from('<H',raw,offset)[0]==65535
            struct.pack_into('<H',image,offset,at//256)
            allowed.update(range(at,at+256));allowed.update((offset,offset+1))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(raw,image)))
        layout['free_bytes']-=pages*256;layout['used_bytes']+=pages*256
        layout['sha256']=hashlib.sha256(image).hexdigest()
        layout['native_glyph_extension']=dict(format='exact second catalog',virtual=VIRTUAL,bytes=len(blob),
            first_id=len(old)+1,classes=len(ordered),pages=locations,original_class_ids_preserved=True)
        (out/f'fight-{match:02}.bin').write_bytes(image);bind(out/f'fight-{match:02}.bin',layout['sha256'])
        (out/f'fight-{match:02}.json').write_text(json.dumps(layout,indent=2)+'\n');bind(out/f'fight-{match:02}.json')
        cases.append(dict(match=match,sha256=layout['sha256'],free_bytes=layout['free_bytes'],pages=locations))
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        image_ABI='PN52',original_classes=len(old),extension_classes=len(ordered),total_classes=len(old)+len(ordered),
        original_class_ids_preserved=True,original_catalog_unchanged=True,extension_bytes=len(blob),extension_pages=pages,
        extension_virtual=VIRTUAL,minimum_free_bytes=min(c['free_bytes'] for c in cases),
        new_row_templates_supplied=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS glyph extension:',len(ordered),'classes;',len(blob),'bytes;',report['minimum_free_bytes'],'minimum free',flush=True)


if __name__=='__main__':main()
