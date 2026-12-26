#!/usr/bin/env python3
"""Allocate known native fight resources and relocate every frozen row record.

This is a storage component, not a playable image: native row-dispatch metadata
and later-round initialization are not supplied. Obsolete Mac/font consumers
must be replaced before this layout can be used by a frontend.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from prototype_128k_roster_atlas import Layout
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from build_crowd_assets import descriptors as decode_descriptors
from pose_codec import pack
from triplet_crowd_codec import indexed_lut,inverse_lut
from native_pose_delta import choose as choose_pose_programs,restore as restore_pose_programs

ROOT=Path(__file__).resolve().parents[1]
CAPACITY=131072
FIXED=dict(extra=31232,rgb=31744,header=32768,crowd_cache=33280,
    crowd_native=41472,ring=65536,crowd_front=122176,crowd_back=124800,
    command_front=127424,command_back=128792,pose_cache=130176,index_lut=130688)


def holes(layout):
    at=0;result=[]
    for region in sorted(layout.regions,key=lambda r:r['address']):
        end=region['address']
        if at<end:result.extend((lo,hi) for lo,hi in ((at,min(end,65536)),(max(at,65536),end)) if hi>lo)
        at=end+region['bytes']
    if at<CAPACITY:result.append((at,CAPACITY))
    return result


def place_pool(layout,pool):
    segments=[];logical=0
    for lo,hi in sorted(holes(layout),key=lambda r:(-(r[1]-r[0]),r[0])):
        n=min(hi-lo,len(pool)-logical)
        if n<22:continue
        layout.place('row_pool_'+str(len(segments)),pool[logical:logical+n],address=lo)
        segments.append(dict(logical=logical,address=lo,bytes=n))
        logical+=n
        if logical==len(pool):break
        logical-=21 # Preserve records straddling a logical split.
    assert logical==len(pool),('Row pool does not fit',len(pool),logical)
    def address(offset):
        for segment in segments:
            delta=offset-segment['logical']
            if 0<=delta and delta+22<=segment['bytes']:
                result=segment['address']+delta
                assert result//65536==(result+21)//65536
                assert layout.image[result:result+22]==pool[offset:offset+22]
                return result
        raise AssertionError(('Unmapped record',offset))
    return segments,address


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefixes',type=Path,required=True)
    p.add_argument('--legacy-tables',type=Path,required=True)
    p.add_argument('--initializers',type=Path,required=True)
    p.add_argument('--codecs',type=Path,nargs='+',required=True)
    p.add_argument('--pose-deltas',action='store_true',help='Use lossless parent patches, at most three ancestors')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    prefix_manifest=json.loads(read(a.prefixes/'validation.json'));assert prefix_manifest['passed']
    legacy_manifest=json.loads(read(a.legacy_tables/'validation.json'));assert legacy_manifest['passed']
    init_manifest=json.loads(read(a.initializers/'validation.json'));assert init_manifest['passed'] and init_manifest['zero_fill_required']
    codecs={}
    for folder in a.codecs:
        manifest=json.loads(read(folder/'validation.json'));assert manifest['passed'] and manifest['semantic_tired']
        for case in manifest['cases']:
            assert case['match'] not in codecs
            codecs[case['match']]=(folder,case)
    assert set(codecs)==set(range(14))
    cartridge=read(ROOT/'default/PUNCHOUT.UZE');cases=[]
    for match in range(14):
        old=json.loads(read(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.json'))
        old_image=read(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin')
        fight=resource(cartridge,match);count,height=struct.unpack_from('<HB',fight,10)
        assert 320+count*4<=512
        bodies=[pose_pixels(fight,i) for i in range(count)]
        directory,codec=codecs[match];folder=directory/f'fight-{match:02}'
        pool=read(folder/'rows.bin');records=json.loads(read(folder/'records.json'))
        normal=read(folder/'tables-normal.bin');tired=read(folder/'tables-tired.bin')
        by_pixels={bytes.fromhex(r['semantic_pixels']):r for r in records}
        assert len(by_pixels)==len(records)
        changed=[i for i,(x,y) in enumerate(zip(normal,tired)) if x!=y]
        assert all(normal[i]==0 and tired[i]==134 for i in changed)
        palette_patch=struct.pack('<H',len(changed))+b''.join(struct.pack('<H',i) for i in changed)
        legacy=read(a.legacy_tables/f'tables-{match:02}.bin')
        assert hashlib.sha256(legacy).hexdigest()==legacy_manifest['cases'][match]['sha256']
        initializer=read(a.initializers/f'init-{match:02}.bin')
        assert hashlib.sha256(initializer).hexdigest()==init_manifest['cases'][match]['sha256']
        prefix=read(a.prefixes/f'prefix-{match:02}.bin')
        assert hashlib.sha256(prefix).hexdigest()==prefix_manifest['cases'][match]['sha256']
        native_bytes=prefix_manifest['cases'][match]['native_bytes']
        crowd_old=next(r for r in old['regions'] if r['name']=='crowd_native')
        crowd=bytearray(old_image[crowd_old['address']:crowd_old['address']+crowd_old['bytes']])
        init_at=struct.unpack_from('<I',crowd,32)[0]
        assert init_at<len(crowd)
        crowd=crowd[:init_at]+initializer
        struct.pack_into('<I',crowd,4,len(crowd));struct.pack_into('<I',crowd,36,len(crowd))
        crowd_lut,_=indexed_lut(fight,normal);inverse,shift=inverse_lut(fight)
        guess=old['compressed_pose_command_bytes'];attempts=[]
        for attempt in range(16):
            layout=Layout()
            layout.place('native_sparse_rom',prefix[:native_bytes],address=0)
            layout.place('tile_streams_and_shadow',prefix[5632:8192],address=5632)
            layout.place('sfx',old_image[12288:19024],address=12288)
            layout.place('dmc_pcm_music',old_image[22352:31232],address=22352)
            for name,size in [('extra',512),('header',512),('crowd_cache',8192),
                ('crowd_front',2624),('crowd_back',2624),('command_front',1368),('command_back',1368),('pose_cache',448)]:
                layout.place(name,size=size,address=FIXED[name])
            layout.place('body_rgb_tables',normal,address=FIXED['rgb'])
            layout.place('crowd_native',crowd,address=FIXED['crowd_native'])
            layout.place('ring',old_image[65536:72704],address=FIXED['ring'])
            layout.place('crowd_index_lut',crowd_lut,address=FIXED['index_lut'])
            legacy_at=layout.place('legacy_tables',legacy,align=8)
            patch_at=layout.place('tired_palette_patch',palette_patch,align=2)
            descriptor_at=layout.place('opponent_pose_descriptors',size=guess,align=8)
            segments,row_address=place_pool(layout,pool)
            descriptors=bytearray();pose_directory=bytearray();pose_commands=[];full_programs=[]
            for body in bodies:
                commands=bytearray()
                for y in range(height):
                    rgb=bytes(fight[48+v] for b in body[y*32:y*32+32] for v in (b>>4,b&15))
                    r=by_pixels[rgb];origin=body[height*32+y];x=origin-r['phase']
                    assert 0<=x<128
                    physical=row_address(r['normal_offset'])
                    commands+=struct.pack('<HB',physical&65535,x|(physical>>16)*128)
                    encoded=layout.image[physical:physical+22]
                    restored=bytes(normal[c*256+code] for code in encoded[:21] for c in range(3))+bytes([encoded[21]^fight[48]])
                    canvas=bytearray([fight[48]])*192;expected=bytearray(canvas)
                    canvas[x:x+64]=restored;expected[origin:origin+64]=rgb
                    assert canvas==expected,('Relocated opponent graphics',match,y)
                coded=bytearray()
                for channel in range(3):
                    plane=commands[channel::3]
                    coded+=pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane)))
                assert len(coded)<=448
                pose_commands.append(bytes(commands));full_programs.append(bytes(coded))
            programs=(choose_pose_programs(pose_commands,full_programs) if a.pose_deltas else
                [dict(parent=None,program=coded,depth=0) for coded in full_programs])
            for item in programs:
                parent=0 if item['parent'] is None else item['parent']+1
                pose_directory+=struct.pack('<HH',len(descriptors),len(item['program'])|(parent<<9))
                descriptors+=item['program']
            assert restore_pose_programs(programs,height)==pose_commands
            attempts.append(dict(reserved=guess,required=len(descriptors),row_segments=len(segments)))
            if len(descriptors)<=guess:break
            guess=len(descriptors)
        else:raise AssertionError(('Descriptor placement did not converge',match,attempts))
        layout.image[descriptor_at:descriptor_at+len(descriptors)]=descriptors
        # Release an unused reservation tail without moving any encoded rows.
        next(r for r in layout.regions if r['name']=='opponent_pose_descriptors')['bytes']=len(descriptors)
        restored_programs=[]
        for pose in range(count):
            offset,token=struct.unpack_from('<HH',pose_directory,pose*4);parent=token>>9
            restored_programs.append(dict(parent=parent-1 if parent else None,
                program=bytes(layout.image[descriptor_at+offset:descriptor_at+offset+(token&511)])))
        assert restore_pose_programs(restored_programs,height)==pose_commands
        relocated=bytearray(legacy)
        for index,segment in enumerate(legacy_manifest['cases'][match]['segments']):
            physical=legacy_at+segment['offset'];assert physical%8==0
            struct.pack_into('<H',relocated,index*6+4,physical//8)
        layout.image[legacy_at:legacy_at+len(relocated)]=relocated
        header=bytearray(old_image[32768:33280]);header[:4]=b'PND8' if a.pose_deltas else b'PN38'
        blank=by_pixels[bytes([fight[48]])*64]
        struct.pack_into('<I',header,24,row_address(blank['normal_offset']))
        struct.pack_into('<I',header,28,legacy_at);struct.pack_into('<I',header,32,descriptor_at)
        header[320:320+len(pose_directory)]=pose_directory
        layout.image[32768:33280]=header
        extra=bytearray(512)
        struct.pack_into('<IIB',extra,312,FIXED['crowd_native'],FIXED['rgb'],codec['codec']['mutable_start'])
        struct.pack_into('<II',extra,321,0,FIXED['index_lut'])
        extra[329:393]=inverse;extra[393]=shift
        struct.pack_into('<I',extra,394,patch_at)
        layout.image[31232:31744]=extra
        row_locations=[]
        for r in records:
            addresses=[row_address(r[key]) for key in ('normal_offset','tired_offset')]
            row_locations.append(dict(semantic_pixels=r['semantic_pixels'],phase=r['phase'],normal=addresses[0],tired=addresses[1]))
        used=sum(r['bytes'] for r in layout.regions)
        assert layout.image[12288:19024]==old_image[12288:19024] and layout.image[22352:31232]==old_image[22352:31232]
        file=out/f'fight-{match:02}.bin';file.write_bytes(layout.image)
        (out/f'rows-{match:02}.json').write_text(json.dumps(row_locations)+'\n')
        report=dict(match=match,capacity=CAPACITY,used_bytes=used,free_bytes=CAPACITY-used,
            fixed_addresses=FIXED,regions=layout.regions,row_segments=segments,rows=len(records),
            normal_tired_record_addresses_checked=2*len(records),opponent_poses=count,opponent_rows=count*height,
            pose_descriptor_reserved=guess,pose_descriptor_bytes=len(descriptors),allocation_attempts=attempts,
            parent_pose_programs=sum(item['parent'] is not None for item in programs),
            maximum_pose_parent_depth=max(item['depth'] for item in programs),
            native_initializer_bytes=len(initializer),old_initializer_bytes=crowd_old['bytes']-init_at,
            palette_patch_cells=len(changed),audio_unchanged=True,graphics_records_byte_exact=True,
            sha256=hashlib.sha256(layout.image).hexdigest())
        (out/f'fight-{match:02}.json').write_text(json.dumps(report,indent=2)+'\n');cases.append(report)
        print('Allocated native known resources',match,'free',CAPACITY-used,'descriptor',len(descriptors),'/',guess,flush=True)
    read(Path(__file__))
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(passed=True,status='complete',component_only=True,runtime_integrated=False,ship_eligible=False,
        capacity=CAPACITY,known_resources_allocated=True,native_row_dispatch_metadata_allocated=False,
        pose_deltas=a.pose_deltas,
        round_two_three_initializers_allocated=False,obsolete_mac_font_consumers_replaced=False,
        whole_campaign_readset_verified=False,whole_bout_pacing_verified=False,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS14 known-resource layouts; minimum free',report['minimum_free_bytes'])


if __name__=='__main__':main()
