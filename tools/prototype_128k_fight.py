"""Offline, lossless fight-phase packing experiment; never modifies a UZE.

PF addresses become virtual: main-thread reads decode independent 256-byte
blocks. Two expanded opponent poses keep compressed data out of the raster ISR.
This proves storage and source reconstruction, not AVR speed or intro playback.
An alternate phase image retains the existing host-native intro resources and
reserves a decoded first opponent pose while the full fight is already resident.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
from collections import OrderedDict

from resident_lz import pack, unpack
from build_crowd_assets import descriptors

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'default/crowd-playable'
OUTPUT = ROOT / 'default/128k-packing-prototype'
CAPACITY = 131072
BLOCK = 256


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack_padded(data, size):
    try:
        return unpack(data, size)
    except AssertionError as error:
        produced, expected, consumed, total = error.args[0]
        assert produced == expected == size and total == len(data)
        return unpack(data[:consumed], size)


def block_pack(raw, *, literal_pages=()):
    count = (len(raw) + BLOCK - 1) // BLOCK
    result = bytearray(struct.pack('<4sHHI', b'BPF1', BLOCK, count, len(raw)))
    result += bytes(count * 8)
    for i in range(count):
        block = raw[i*BLOCK:(i+1)*BLOCK]
        coded = block if i in literal_pages else pack(block, 9)
        literal = len(coded) >= len(block)
        payload = block if literal else coded
        struct.pack_into('<IHH', result, 12+i*8, len(result), len(payload),
                         len(block) | (0x8000 if literal else 0))
        result += payload
    return bytes(result)


class VirtualPF:
    def __init__(self, blob):
        self.blob = blob
        magic, self.block, self.count, self.size = struct.unpack_from('<4sHHI', blob)
        assert magic == b'BPF1' and self.block == BLOCK
        self.cache = OrderedDict()
        self.misses = 0

    def read(self, address, size):
        assert 0 <= address <= address+size <= self.size
        result = bytearray()
        while size:
            index, offset = divmod(address, BLOCK)
            if index not in self.cache:
                at, n, flags = struct.unpack_from('<IHH', self.blob, 12+index*8)
                payload = self.blob[at:at+n]
                raw = payload if flags & 0x8000 else unpack(payload, flags & 0x7fff)
                assert len(raw) == flags & 0x7fff
                self.cache[index] = raw
                self.misses += 1
                if len(self.cache) > 8:
                    self.cache.popitem(last=False)
            self.cache.move_to_end(index)
            part = self.cache[index][offset:offset+size]
            assert part
            result += part
            address += len(part)
            size -= len(part)
        return bytes(result)


def build(match):
    pf = (SOURCE / f'PF{match:02}.DAT').read_bytes()
    cw = (SOURCE / f'CW{match:02}.DAT').read_bytes()
    height = pf[12]
    poses = struct.unpack_from('<H', pf, 10)[0]
    ring_at = struct.unpack_from('<I', pf, 40)[0] - 32768
    common_at = struct.unpack_from('<I', pf, 44)[0] - 32768
    prefix = pf[:ring_at]  # All fighter pixels, scripts, descriptors and mappings.
    common = unpack_padded(pf[common_at:], pf[20]*256)
    ring_bytes, ring_blocks = struct.unpack_from('<HH', pf, ring_at)
    ring = unpack(pf[ring_at+4:ring_at+ring_bytes], ring_blocks*256)
    cw_base = struct.unpack_from('<I', cw, 36)[0]
    assert 512 <= cw_base <= len(cw)
    # Expanded ready-row tables are optional acceleration. The virtual PF's
    # original compressed descriptors reconstruct the same rows and origins.
    crowd = bytearray(cw[:cw_base])
    crowd[256:512] = bytes(256)
    struct.pack_into('<I', crowd, 4, len(crowd))
    packed = block_pack(prefix)
    virtual = VirtualPF(packed)
    assert virtual.read(0, len(prefix)) == prefix

    descriptor_at = struct.unpack_from('<I', pf, 32)[0] - 32768
    total_rows = 0
    cold_blocks = []
    for pose in range(poses):
        virtual.cache.clear()
        virtual.misses = 0
        off, n = struct.unpack('<HH', virtual.read(320+pose*4, 4))
        rows = descriptors(virtual.read(descriptor_at+off, n), height)
        original_rows = descriptors(prefix[descriptor_at+off:descriptor_at+off+n], height)
        assert rows == original_rows
        staged = bytearray()
        for lo, hi, flags in rows:
            address = lo + 256*hi + ((flags >> 7) << 16) - 32768
            raw = virtual.read(address, 32)
            assert raw == prefix[address:address+32]
            staged += raw
            total_rows += 1
        assert len(staged) == height*32
        cold_blocks.append(virtual.misses)

    image = bytearray(CAPACITY)
    regions = {}
    cursor = 0

    def place(name, data=None, size=None):
        nonlocal cursor
        cursor = (cursor+255) & ~255
        n = len(data) if data is not None else size
        assert cursor+n <= CAPACITY, (match, name, cursor+n-CAPACITY)
        regions[name] = dict(offset=cursor, bytes=n)
        if data is not None:
            image[cursor:cursor+n] = data
            assert image[cursor:cursor+n] == data
        cursor += n

    place('common', common)  # Preserve the common graphics' existing origin 0.
    place('ring', ring)
    place('directory', size=512)
    place('virtual_fight', packed)
    place('crowd_profiles', crowd)
    # Persistent across both phases; virtual PF addresses and shared data never
    # relocate at the transition. First pose can be prepared during the intro.
    place('virtual_read_cache', size=8*(BLOCK+4))
    place('opponent_front', size=height*32)
    persistent_end = cursor
    # Clean strip is read from the ring's existing rows 48..79, not duplicated.
    # Two 2560-byte strips, each with 64 bytes of dirty bounds.
    place('crowd_front', size=2624)
    place('crowd_back', size=2624)
    place('crowd_cache_8', size=8*1024)
    place('opponent_back', size=height*32)
    place('pose_row_origins', size=height*2)

    def write_directory(target, layout, phase):
        header = bytearray(b'P128' + struct.pack('<HHII', 1, len(layout), match, phase))
        for name, region in layout.items():
            header += struct.pack('<24sII', name.encode(), region['offset'], region['bytes'])
        assert len(header) <= 512
        at = layout['directory']['offset']
        target[at:at+512] = header.ljust(512, b'\0')

    write_directory(image, regions, 0)
    # Independent reconstruction from the actual serialized image.
    at = regions['virtual_fight']['offset']
    assert VirtualPF(bytes(image[at:at+len(packed)])).read(0, len(prefix)) == prefix
    for name, expected in [('common', common), ('ring', ring), ('crowd_profiles', crowd)]:
        region = regions[name]
        assert image[region['offset']:region['offset']+region['bytes']] == expected

    fight_cursor = cursor
    fight_regions = dict(regions)
    fight_image = image
    # PNI0 contains standalone NES patterns/state/audio; it does not reference
    # obsolete PF addresses. Reuse these already generated native intro assets.
    native_dir = ROOT / 'default/playable/native-intro'
    native = (native_dir / f'{match:02}.pni').read_bytes()
    native_report = json.loads((native_dir / f'{match:02}-prototype.json').read_text())
    assert native[:4] == b'PNI0'
    sizes = struct.unpack_from('<5I', native, 18)
    payloads = {'header': native[:64]}
    at = 64
    for name, n in zip(('patterns', 'lookup', 'timing', 'audio', 'state_stream'), sizes):
        payloads[name] = native[at:at+n]
        assert len(payloads[name]) == n
        at += n
    assert at == len(native)
    # The archived PNI audio predates later APU capture fixes. Refresh it from
    # the same current NES reference used by test_native_intro_resource.
    import native_intro_prototype as native_codec
    first_time = struct.unpack_from('<H', payloads['timing'])[0]
    reference = native_codec.ci.capture(match)
    payloads['audio'] = (struct.pack('<5H', 10, 0, 0, 0, 0) +
                         native_codec.encode(reference['audio'][first_time:], None) + bytes(17))
    native_report['costs']['audio'] = len(payloads['audio'])
    native_header = bytearray(payloads['header'])
    struct.pack_into('<I', native_header, 18+3*4, len(payloads['audio']))
    payloads['header'] = bytes(native_header)
    regions = {k: v for k, v in fight_regions.items() if v['offset'] < persistent_end}
    image = bytearray(CAPACITY)
    image[:persistent_end] = fight_image[:persistent_end]
    cursor = persistent_end
    # Tighter 16-byte packing for intro's small records; decoder history keeps
    # a 256-byte aligned start, as required by the original native prototype.
    for name, n in native_report['costs'].items():
        assert name not in regions
        cursor = (cursor+255) & ~255 if name == 'decoder_history' else (cursor+15) & ~15
        assert cursor+n <= CAPACITY, (match, 'intro', name, cursor+n-CAPACITY)
        regions['intro_'+name] = dict(offset=cursor, bytes=n)
        if name in payloads:
            assert len(payloads[name]) == n
            image[cursor:cursor+n] = payloads[name]
            assert image[cursor:cursor+n] == payloads[name]
        cursor += n
    # The full directory is external JSON: all 19 regions exceed the compact
    # fight directory. The reserved header records the native phase identity.
    at = regions['directory']['offset']
    image[at:at+512] = (b'P128'+struct.pack('<HHII', 1, 0, match, 1)).ljust(512, b'\0')
    for name in ('common', 'ring', 'virtual_fight', 'crowd_profiles'):
        a = regions[name]['offset']; n = regions[name]['bytes']
        assert image[a:a+n] == fight_image[a:a+n]
    intro = dict(occupied_bytes=cursor, free_bytes=CAPACITY-cursor, regions=regions,
                 native_resource_sha256=digest(native), image_sha256=digest(image),
                 refreshed_audio_bytes=len(payloads['audio']),
                 first_pose_reserved=True, all_fight_data_already_resident=True,
                 timing_verified=False)
    (OUTPUT / f'I{match:02}.bin').write_bytes(image)

    report = dict(match=match, capacity=CAPACITY, occupied_bytes=fight_cursor,
                  free_bytes=CAPACITY-fight_cursor, regions=fight_regions, intro=intro,
                  virtual_fight_raw_bytes=len(prefix), virtual_fight_packed_bytes=len(packed),
                  expanded_crowd_rows_removed=len(cw)-cw_base,
                  verified_poses=poses, verified_rows=total_rows,
                  cold_pose_block_decodes_max=max(cold_blocks),
                  cold_pose_block_decodes_mean=sum(cold_blocks)/len(cold_blocks),
                  source_pf_sha256=digest(pf), source_cw_sha256=digest(cw),
                  image_sha256=digest(fight_image),
                  scope='fight/intro phase storage and host reconstruction; no AVR timing proof',
                  intro_included=True)
    (OUTPUT / f'F{match:02}.bin').write_bytes(fight_image)
    (OUTPUT / f'{match:02}.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'{match:02}: fight {fight_cursor:,} used; intro {cursor:,} used; '
          f'peak free {CAPACITY-max(cursor, fight_cursor):,}; '
          f'{len(prefix):,} -> {len(packed):,} fight bytes; '
          f'{total_rows:,} rows exact', flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('matches', type=int, nargs='*', default=list(range(14)))
    args = parser.parse_args()
    OUTPUT.mkdir(exist_ok=True)
    reports = [build(match) for match in args.matches]
    (OUTPUT / 'validation.json').write_text(json.dumps(reports, indent=2)+'\n')
    summary = dict(
        matches=len(reports), verified_fight_poses=sum(r['verified_poses'] for r in reports),
        verified_fight_rows=sum(r['verified_rows'] for r in reports),
        worst_match=max(reports, key=lambda r:max(r['occupied_bytes'], r['intro']['occupied_bytes']))['match'],
        worst_fight_bytes=max(r['occupied_bytes'] for r in reports),
        worst_intro_bytes=max(r['intro']['occupied_bytes'] for r in reports),
        minimum_intro_free=min(r['intro']['free_bytes'] for r in reports),
        playable_unchanged_sha256=digest((ROOT / 'default/PUNCHOUT.UZE').read_bytes()),
        avr_timing_verified=False, avr_flash_measured=False)
    (OUTPUT / 'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
