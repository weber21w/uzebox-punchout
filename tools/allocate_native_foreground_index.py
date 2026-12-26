#!/usr/bin/env python3
"""Replace derived whole-pose programs with an FG62 live OAM source index.

All original ROM/graphics/audio and all source IDs are retained. The legacy
pose count/pointer are cleared so these component images cannot use that
frontend. This does not select a production renderer or package a cartridge.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_native_packed_layout import holes
from pack_native_packet_rows import restore

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('layouts','index','output'):
        p.add_argument('--'+name,type=Path,required=True)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or actual == expected,path
        bindings[str(path.resolve())] = actual
        return raw

    reports = []
    for folder in (a.layouts,a.index):
        report = json.loads(bind(folder/'validation.json'))
        assert report['passed']
        for path,digest in report['source_bindings'].items():
            bind(Path(path),digest)
        reports.append(report)
    assert reports[0]['source_cache']=='SC57' and reports[1]['format']=='FG62'
    assert len(reports[1]['cases'])==14
    for path in (Path(__file__),ROOT/'tools/build_native_packed_layout.py',ROOT/'tools/pack_native_packet_rows.py'):
        bind(path)
    cases = []
    for previous,current in zip(reports[0]['cases'],reports[1]['cases']):
        match = previous['match']
        assert current['match']==match
        original = bind(a.layouts/f'fight-{match:02}.bin',previous['sha256'])
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        image = bytearray(original)
        index = bind(a.index/f'index-{match:02}.bin')
        packet = bind(a.index/f'packets-{match:02}.bin')
        old_packet = bytearray(layout['packed_records']['bytes'])
        for part in layout['packed_records']['segments']:
            old_packet[part['logical']:part['logical']+part['bytes']] = original[part['address']:part['address']+part['bytes']]
        old_rows = layout['packed_records']['records']
        count = struct.unpack_from('<H',packet,4)[0]
        assert struct.unpack_from('<H',index,18)[0]==count
        assert all(restore(packet,i)==restore(old_packet,i) for i in range(old_rows))
        lookup = b''.join(original[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        old_regions = list(layout['regions'])
        old_pose = next(r for r in old_regions if r['name']=='opponent_pose_descriptors')
        removed = [r for r in old_regions if r==old_pose or r['name'].startswith('native_row_lookup_') or
                   (packet!=old_packet and r['name'].startswith('direct_records_'))]
        layout['regions'] = [r for r in old_regions if r not in removed]

        def put(name,raw,at):
            assert raw and at//65536==(at+len(raw)-1)//65536
            assert all(at+len(raw)<=r['address'] or at>=r['address']+r['bytes'] for r in layout['regions'])
            image[at:at+len(raw)] = raw
            layout['regions'].append(dict(name=name,address=at,bytes=len(raw)))

        def allocate(name,raw,preferred=None):
            options = [(int(preferred is None or not lo<=preferred<=hi-len(raw)), hi-lo,
                        preferred if preferred is not None and lo<=preferred<=hi-len(raw) else lo)
                       for lo,hi in holes(layout['regions']) if hi-lo>=len(raw)]
            assert options,(match,name,len(raw),'No bank-contained placement')
            _,_,at = min(options)
            put(name,raw,at)
            return at

        extra = layout['fixed_addresses']['extra']
        if packet!=old_packet:
            at = allocate('direct_records_0',packet,layout['packed_records']['segments'][0]['address'])
            parts = [dict(logical=0,address=at,bytes=len(packet))]
            directory = b'PT52'+struct.pack('<HBB',len(packet),1,match)+struct.pack('<H',0)+at.to_bytes(3,'little')+struct.pack('<H',len(packet))
            image[extra+437:extra+480] = directory.ljust(43,b'\0')
            layout['packed_records'].update(bytes=len(packet),records=count,segments=parts)
        at = allocate('native_foreground_index',index,old_pose['address'])
        image[extra+32:extra+43] = b'FG62'+bytes((match,1))+at.to_bytes(3,'little')+struct.pack('<H',len(index))
        struct.pack_into('<H',image,extra+26,count)
        struct.pack_into('<H',image,32778,0)
        struct.pack_into('<I',image,32800,0)
        parts = []
        logical = 0
        for lo,hi in sorted(holes(layout['regions']),key=lambda h:(-(h[1]-h[0]),h[0])):
            n = min(hi-lo,len(lookup)-logical)
            if not n:continue
            put(f'native_row_lookup_{len(parts)}',lookup[logical:logical+n],lo)
            parts.append(dict(logical=logical,address=lo,bytes=n))
            logical += n
            if logical==len(lookup):break
        assert logical==len(lookup) and len(parts)<=6
        directory = b'NR52'+struct.pack('<HBH',704,len(parts),len(lookup))
        for part in parts:
            directory += part['address'].to_bytes(3,'little')+struct.pack('<H',part['bytes'])
        image[extra+398:extra+437] = directory.ljust(39,b'\0')
        layout['native_row_lookup'].update(segments=parts,directory_bytes=len(directory))
        assert b''.join(image[s['address']:s['address']+s['bytes']] for s in parts)==lookup
        layout['foreground_index'] = dict(format='FG62',directory=extra+32,address=at,bytes=len(index),
            groups=current['normalized_keys'],legacy_pose_frontend_disabled=True)
        allowed = set(range(extra+26,extra+28))|set(range(extra+32,extra+43))|set(range(extra+398,extra+480))
        allowed.update(range(32778,32780));allowed.update(range(32800,32804))
        for r in [*removed,*[r for r in layout['regions'] if r not in old_regions]]:
            allowed.update(range(r['address'],r['address']+r['bytes']))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(original,image)))
        for r in old_regions:
            if r not in removed and r['name'] not in ('header','extra'):
                start,n = r['address'],r['bytes']
                assert image[start:start+n]==original[start:start+n],(match,r['name'])
        ordered = sorted(layout['regions'],key=lambda r:r['address'])
        assert len(image)==131072 and all(r['address']+r['bytes']<=131072 for r in ordered)
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(ordered,ordered[1:]))
        layout['used_bytes'] = sum(r['bytes'] for r in ordered)
        layout['free_bytes'] = 131072-layout['used_bytes']
        assert layout['free_bytes']==previous['free_bytes']+old_pose['bytes']-len(index)-(len(packet)-len(old_packet))
        layout['sha256'] = hashlib.sha256(image).hexdigest()
        for name,data in ((f'fight-{match:02}.bin',image),(f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode())):
            (out/name).write_bytes(data)
            bind(out/name)
        item = dict(match=match,sha256=layout['sha256'],index_address=at,index_bytes=len(index),
            groups=current['normalized_keys'],records=count,free_bytes=layout['free_bytes'],
            old_pose_program_bytes_reclaimed=old_pose['bytes'],packet_segments=len(layout['packed_records']['segments']),
            metadata_segments=len(parts))
        cases.append(item)
        print('PASS allocated live foreground index',item,flush=True)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report = dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        image_ABI='PN52',source_cache='SC57',foreground_index='FG62',legacy_pose_frontend_disabled=True,
        complete_original_ROM_banks_retained=True,all_graphics_rows_and_audio_retained=True,
        all_old_source_IDs_retained=True,glyph_metadata_operands_unchanged=True,capacity=131072,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
