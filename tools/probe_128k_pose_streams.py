"""Measure standalone lossless opponent poses in the two-bank fight budget."""
import argparse
import json
from pathlib import Path
import struct

from probe_128k_handoff_prep import pose_pixels
from probe_128k_handoff_stream import table_ranges
from probe_128k_round_buffers import CAPACITY, ROOT, resource
from resident_deflate import pack as deflate
from resident_lz import _convert, unpack

BLOCK = 256
ENTRY = struct.Struct('<HH')
BLOCK_ENTRY = struct.Struct('<IH')


def pack_pose(raw):
    padded = raw.ljust((len(raw)+BLOCK-1)//BLOCK*BLOCK, b'\0')
    data = _convert(deflate(padded, 12))
    assert unpack(data, len(padded)) == padded
    return data, padded


def pack_pose_blocks(raw):
    blocks = []
    for at in range(0, len(raw), BLOCK):
        block = raw[at:at+BLOCK]
        packed = _convert(deflate(block, 9))
        if len(packed) >= len(block) or len(packed) > 192:
            blocks.append((block, len(block)|32768))
        else:
            blocks.append((packed, len(block)))
    return blocks


def decode_pose_blocks(data, size):
    output = bytearray()
    at = 0
    while len(output) < size:
        length = data[at]
        at += 1
        raw_size = min(BLOCK, size-len(output))
        if length == 255:
            output.extend(data[at:at+raw_size])
            at += raw_size
        else:
            output.extend(unpack(data[at:at+length], raw_size))
            at += length
    assert at == len(data)
    return output


def pose_row_delta(anchor, pose, height):
    """Address rows in a fixed anchor or in this pose's new-row buffer."""
    rows = {anchor[y*32:y*32+32]: y for y in range(height)}
    changes = bytearray()
    indexes = []
    for y in range(height):
        row = pose[y*32:y*32+32]
        if row not in rows:
            rows[row] = height+len(changes)//32
            changes.extend(row)
        indexes.append(rows[row])
    return indexes, bytes(changes)


def measure_anchor(cartridge, match):
    fight = resource(cartridge, match)
    count, height = struct.unpack_from('<HB', fight, 10)
    poses = list(dict.fromkeys(pose_pixels(fight, pose) for pose in range(count)))
    # Rank candidate anchors by total new-row bytes before spending time
    # compressing the winner. Duplicate complete poses share one record.
    anchor = min(poses,key=lambda candidate: sum(len(pose_row_delta(candidate,pose,height)[1])
                                               for pose in poses))
    packed_anchor, _ = pack_pose(anchor)
    archive = 8+count*BLOCK_ENTRY.size+len(packed_anchor)
    worst = 0
    for pose in poses:
        indexes, changes = pose_row_delta(anchor,pose,height)
        wide = max(indexes)>255
        index_bytes = struct.pack(f'<{height}H', *indexes) if wide else bytes(indexes)
        metadata = index_bytes+pose[height*32:]
        blocks = pack_pose_blocks(metadata+changes)
        encoded = b''.join(bytes((255 if size&32768 else len(data),))+data
                            for data,size in blocks)
        decoded = decode_pose_blocks(encoded,len(metadata)+len(changes))
        count_bytes = len(index_bytes)
        decoded_indexes = (struct.unpack(f'<{height}H',decoded[:count_bytes]) if wide
                           else decoded[:count_bytes])
        rows = anchor[:height*32]+decoded[len(metadata):]
        pixels = b''.join(rows[index*32:index*32+32] for index in decoded_indexes)
        assert pixels+decoded[count_bytes:len(metadata)] == pose
        # Width and number of new rows precede the independent blocks.
        archive += len(encoded)+2
        worst = max(worst,len(changes))
    row = measure(cartridge,match,blocked=True)
    regions = row['regions']
    regions.update(pose_archive=archive,pose_buffers=height*32+2*(worst+3*height))
    used = sum((size+255)//256*256 for size in regions.values())
    return dict(row,aligned_bytes=used,remaining_bytes=CAPACITY-used,
                anchor_pose=next(i for i in range(count) if pose_pixels(fight,i)==anchor),
                maximum_new_row_bytes=worst)


def pack_poses(fight, *, blocked=False):
    count, height = struct.unpack_from('<HB', fight, 10)
    entry = BLOCK_ENTRY if blocked else ENTRY
    header = struct.pack('<4sHH', b'PSB1' if blocked else b'PPS1', count, height)
    archive = bytearray(header + bytes(count*entry.size))
    seen = {}
    for pose in range(count):
        raw = pose_pixels(fight, pose)
        if raw not in seen:
            if blocked:
                data = b''.join(bytes((255 if size&32768 else len(data),)) + data
                                for data,size in pack_pose_blocks(raw))
            else:
                data, _ = pack_pose(raw)
            seen[raw] = len(archive), len(data)
            archive.extend(data)
        entry.pack_into(archive, len(header)+pose*entry.size, *seen[raw])
    for pose in range(count):
        start, length = entry.unpack_from(archive, len(header)+pose*entry.size)
        size = 33*height
        data = archive[start:start+length]
        raw = decode_pose_blocks(data, size) if blocked else unpack(data, (size+255)//256*256)
        assert raw[:size] == pose_pixels(fight, pose) and not any(raw[size:])
    return bytes(archive), count, height, len(seen)


def measure(cartridge, match, *, blocked=False):
    fight = resource(cartridge, match)
    crowd = resource(cartridge, 96+match)
    archive, poses, height, unique = pack_poses(fight, blocked=blocked)
    table_end = struct.unpack_from('<I', fight, 40)[0]-32768
    table_start = min(at for _,_,at in table_ranges(fight))
    # This is a capacity calculation. Keep the common resource and crowd
    # profiles expanded, and reserve independent front/back pose buffers.
    regions = {
        'fighter_header': 320,
        'pose_archive': len(archive),
        'gameplay_tables': table_end-table_start,
        'common_expanded': fight[20]*256,
        'ring': 7168,
        'crowd_profiles': struct.unpack_from('<I', crowd, 36)[0],
        'crowd_buffers': 2*2624,
        'pose_buffers': 2*((33*height+255)//256*256),
    }
    aligned = {name: (size+255)//256*256 for name, size in regions.items()}
    return dict(match=match, poses=poses, unique_poses=unique, height=height,
                regions=regions, aligned_bytes=sum(aligned.values()),
                remaining_bytes=CAPACITY-sum(aligned.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--independent-blocks', action='store_true')
    parser.add_argument('--anchor-rows', action='store_true')
    args = parser.parse_args()
    cartridge = (ROOT/'default/PUNCHOUT.UZE').read_bytes()
    rows = [measure_anchor(cartridge, match) if args.anchor_rows else
            measure(cartridge, match, blocked=args.independent_blocks) for match in range(14)]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(rows, indent=2)+'\n')
    for row in rows:
        print(row['match'], row['poses'], row['unique_poses'],
              row['regions']['pose_archive'], row['remaining_bytes'])


if __name__ == '__main__':
    main()
