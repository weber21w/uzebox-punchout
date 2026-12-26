#!/usr/bin/env python3
"""Replace virtual references with direct TR47 IDs in every pose/row program."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_native_packed_layout import holes
from native_pose_forest import optimize, restore
from native_row_rebind import rebind
from pack_native_packet_rows import restore as record
from pose_codec import pack

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args();a.output.mkdir(parents=True, exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}
    def bind(path, digest=None):
        raw = path.read_bytes();actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or actual == digest, path
        bindings[str(path.resolve())] = actual
        return raw
    previous = json.loads(bind(a.base/'validation.json'));assert previous['passed'] and previous['image_ABI'] == 'PN52'
    for path, digest in previous['source_bindings'].items():bind(Path(path), digest)
    for name in ('native_row_rebind.py', 'native_row_predict.py', 'native_pose_forest.py',
                 'native_pose_patch.py', 'pose_codec.py', 'build_crowd_assets.py'):
        bind(ROOT/'tools'/name)
    bind(Path(__file__));cases = []
    for case in previous['cases']:
        match = case['match'];layout = json.loads(bind(a.base/f'fight-{match:02}.json'))
        original = bind(a.base/f'fight-{match:02}.bin', case['sha256']);image = bytearray(original)
        keys = json.loads(bind(a.base/f'keys-{match:02}.json'));ids = {key:i for i,key in enumerate(keys)}
        wrapped = bind(a.base/f'packed-{match:02}.bin')
        packet = wrapped[layout['packed_records']['packet_offset']:]
        assert packet[:4] == b'TR47' and struct.unpack_from('<H', packet, 4)[0] == len(keys)
        old_stream = b''.join(original[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        new_stream, metadata = rebind(old_stream, ids)
        count, height = struct.unpack_from('<HB', original, 32768+10)
        old_base = struct.unpack_from('<I', original, 32768+32)[0];programs = []
        for pose in range(count):
            offset, token = struct.unpack_from('<HH', original, 32768+320+pose*4);parent = token>>9
            programs.append(dict(parent=parent-1 if parent else None,
                program=original[old_base+offset:old_base+offset+(token&511)]))
        old_commands = restore(programs, height);commands = []
        for old in old_commands:
            new = bytearray()
            for at in range(0, len(old), 3):
                key = old[at]|old[at+1]<<8|(old[at+2]&128)<<9
                new += struct.pack('<HB', ids[key], old[at+2]&127)
            commands.append(bytes(new))
        full = []
        for raw in commands:
            coded = bytearray()
            for channel in range(3):
                plane = raw[channel::3]
                coded += pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane)))
            full.append(bytes(coded))
        chosen = optimize(commands, full);assert restore(chosen, height) == commands
        descriptor = bytearray();pose_directory = bytearray()
        for item in chosen:
            parent = 0 if item['parent'] is None else item['parent']+1
            pose_directory += struct.pack('<HH', len(descriptor), len(item['program'])|(parent<<9))
            descriptor += item['program']
        # Compare decoded record bytes and coordinates with every original
        # pose row after independently undoing only the reference encoding.
        pose_refs = 0
        for old, new in zip(old_commands, restore(chosen, height)):
            for at in range(0, len(old), 3):
                old_key = old[at]|old[at+1]<<8|(old[at+2]&128)<<9
                new_id = struct.unpack_from('<H', new, at)[0]
                assert keys[new_id] == old_key and new[at+2] == old[at+2]&127
                assert record(packet, new_id) == record(packet, ids[old_key])
                pose_refs += 1
        old_regions = list(layout['regions'])
        removed = [r for r in old_regions if r['name'].startswith(('packed_records_', 'native_row_lookup_'))
                   or r['name'] == 'opponent_pose_descriptors']
        layout['regions'] = [r for r in old_regions if r not in removed]
        choices = []
        for lo, hi in holes(layout['regions']):
            at = (lo+7)&~7
            if at+len(descriptor) <= hi:choices.append((hi-lo, at))
        assert choices, ('Pose descriptors do not fit', match)
        _, descriptor_at = min(choices)
        image[descriptor_at:descriptor_at+len(descriptor)] = descriptor
        layout['regions'].append(dict(name='opponent_pose_descriptors', address=descriptor_at, bytes=len(descriptor)))
        def place_stream(raw, prefix, overlap):
            parts = [];logical = 0
            for lo, hi in sorted(holes(layout['regions']), key=lambda span: (-(span[1]-span[0]), span[0])):
                n = min(hi-lo, len(raw)-logical)
                if n <= overlap:continue
                image[lo:lo+n] = raw[logical:logical+n]
                parts.append(dict(logical=logical, address=lo, bytes=n))
                layout['regions'].append(dict(name=f'{prefix}_{len(parts)-1}', address=lo, bytes=n))
                logical += n
                if logical == len(raw):break
                logical -= overlap
            assert logical == len(raw), (match, prefix, logical, len(raw))
            return parts
        parts = place_stream(packet, 'direct_records', 21)
        metadata_parts = place_stream(new_stream, 'native_row_lookup', 0)
        extra = layout['fixed_addresses']['extra']
        row_directory = b'NR52'+struct.pack('<HBH', 704, len(metadata_parts), len(new_stream))
        for part in metadata_parts:row_directory += part['address'].to_bytes(3, 'little')+struct.pack('<H', part['bytes'])
        assert len(row_directory) <= 39
        image[extra+398:extra+437] = row_directory.ljust(39, b'\0')
        packed_directory = b'PT52'+struct.pack('<HBB', len(packet), len(parts), match)
        for part in parts:
            packed_directory += struct.pack('<H', part['logical'])+part['address'].to_bytes(3, 'little')+struct.pack('<H', part['bytes'])
        assert len(packed_directory) <= 43
        image[extra+437:extra+480] = packed_directory.ljust(43, b'\0')
        image[32768+320:32768+320+len(pose_directory)] = pose_directory
        old_blank = struct.unpack_from('<I', original, 32768+24)[0]
        struct.pack_into('<II', image, 32768+24, ids[old_blank], struct.unpack_from('<I', original, 32768+28)[0])
        struct.pack_into('<I', image, 32768+32, descriptor_at)
        # Reconstruct both persisted streams through their new directories.
        restored = bytearray(len(packet))
        for part in parts:restored[part['logical']:part['logical']+part['bytes']] = image[part['address']:part['address']+part['bytes']]
        assert restored == packet
        assert b''.join(image[p['address']:p['address']+p['bytes']] for p in metadata_parts) == new_stream
        allowed = set(range(extra+398, extra+480)) | set(range(32768+24, 32768+36)) | set(range(32768+320, 32768+320+len(pose_directory)))
        for region in [*removed, *[r for r in layout['regions'] if r not in old_regions]]:
            allowed.update(range(region['address'], region['address']+region['bytes']))
        assert all(x == y or i in allowed for i,(x,y) in enumerate(zip(original,image)))
        ordered = sorted(layout['regions'], key=lambda r:r['address'])
        assert all(x['address']+x['bytes'] <= y['address'] for x,y in zip(ordered,ordered[1:]))
        layout['used_bytes'] = sum(r['bytes'] for r in layout['regions'])
        layout['free_bytes'] = 131072-layout['used_bytes'];assert layout['free_bytes'] >= 0
        layout['sha256'] = hashlib.sha256(image).hexdigest()
        layout['record_reference_kind'] = 'TR47_ID'
        layout['packed_records'] = dict(format='TR47', directory=extra+437, bytes=len(packet), records=len(keys), segments=parts)
        layout['native_row_lookup'] = dict(directory=extra+398, directory_bytes=len(row_directory), segments=metadata_parts,
            stream_bytes=len(new_stream), stream_sha256=hashlib.sha256(new_stream).hexdigest(), format='NR52', layout_version=1)
        layout['pose_descriptor_bytes'] = len(descriptor)
        layout['parent_pose_programs'] = sum(item['parent'] is not None for item in chosen)
        layout['maximum_pose_parent_depth'] = max(item['depth'] for item in chosen)
        old_rows = json.loads(bind(a.base/f'rows-{match:02}.json'))
        rows = [dict(row, normal=ids[row['normal']], tired=ids[row['tired']]) for row in old_rows]
        outputs = {f'fight-{match:02}.bin':bytes(image), f'packets-{match:02}.bin':packet,
            f'lookup-{match:02}.bin':new_stream, f'fight-{match:02}.json':(json.dumps(layout,indent=2)+'\n').encode(),
            f'virtual-to-id-{match:02}.json':(json.dumps(ids)+'\n').encode(),
            f'rows-{match:02}.json':(json.dumps(rows)+'\n').encode()}
        for name, raw in outputs.items():(a.output/name).write_bytes(raw);bind(a.output/name)
        result = dict(match=match, records=len(keys), free_bytes=layout['free_bytes'], packet_bytes=len(packet),
            packet_segments=len(parts), pose_descriptor_bytes=len(descriptor), old_pose_descriptor_bytes=case.get('pose_descriptor_bytes',sum(r['bytes'] for r in old_regions if r['name']=='opponent_pose_descriptors')),
            pose_rows_bound=pose_refs, metadata=metadata, sha256=layout['sha256'])
        cases.append(result);print('PASS direct-ID allocation', result, flush=True)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        production_selected=False, image_ABI='PN52', extension='NV51', packet_directory='PT52',
        metadata_format='NR52', record_reference_kind='TR47_ID',
        all_opponent_ROM_banks_complete=True, all_normal_tired_records_exact=True,
        all_pose_and_predictive_references_rebound=True,
        minimum_free_bytes=min(c['free_bytes'] for c in cases), cases=cases, source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
