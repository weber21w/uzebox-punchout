"""Lossless native entrance prototype; does not alter the playable ROM.

State deltas use the existing AVR byte-LZ format. Tile lookup is a sorted
four-byte (bank/tile key, pattern index) table. All storage costs are explicit.
"""
from pathlib import Path
import argparse, bisect, json, pickle, struct, sys, zlib

HERE = Path(__file__).resolve().parent
R = HERE.parent if HERE.name == 'tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0, str(R / 'tools'))
import capture_bout_intros as ci
from resident_lz import _convert, unpack
from resident_deflate import pack as deflate
from extract_playable_audio import encode

P = R/'default/playable/native-intro' if HERE.name == 'tools' else HERE/'combat-fixes/native-intro'
P.mkdir(parents=True, exist_ok=True)
REGS = (0x13, 0x14, 0x15, 0x16, 0x20, 0x22, 0x69, 0xa9, 0x80)
REVERSE = bytes(int(f'{i:08b}'[::-1], 2) for i in range(256))


def flipped(pattern, flags):
    if flags & 1:
        pattern = pattern.translate(REVERSE)
    if flags & 2:
        pattern = pattern[:8][::-1]+pattern[8:][::-1]
    return pattern


def canonical(pattern):
    return min((flipped(pattern, flags), flags) for flags in range(4))


def zero_pack(data):
    """0..127: skip 1..128 zero deltas; 128..255: 1..128 literals."""
    out = bytearray(); i = 0
    while i < len(data):
        zero = data[i] == 0
        end = i+1
        while end < min(i+128, len(data)) and (data[end] == 0) == zero:
            end += 1
        out.append((0 if zero else 128)+end-i-1)
        if not zero:
            out.extend(data[i:end])
        i = end
    return bytes(out)


def zero_unpack(data):
    out = bytearray(); i = 0
    while i < len(data):
        token = data[i]; i += 1; n = (token & 127)+1
        if token & 128:
            out.extend(data[i:i+n]); i += n
        else:
            out.extend(bytes(n))
    return bytes(out)


def restore(raw):
    m = ci.IntroMemory()
    m.ppu[0x2000:0x2800] = raw[:2048]
    m[0x200:0x300] = raw[2048:2304]
    m[0x480:0x4a0] = raw[2304:2336]
    for a, v in zip(REGS, raw[2336:]):
        m[a] = v
    return m


def cropped_frame(raw):
    """Triplet framebuffer with lossless solid-color left/right margins.

    Five-byte row records: offset u16, left triplets, stored triplets, RGB332
    margin color. Budget records in SPI even though idle core SRAM may hold them.
    """
    colors = sorted({raw[i:i+3] for i in range(0, len(raw), 3)})
    assert len(colors) <= 256
    mapping = {rgb:i for i,rgb in enumerate(colors)}
    pixels = bytearray(); commands = bytearray(); restored = bytearray()
    for y in range(232):
        row = raw[y*240:(y+1)*240]; color = row[0]; lo=0; hi=240
        while lo<hi and row[lo:lo+3] == bytes([color])*3:
            lo += 3
        while hi>lo and row[hi-3:hi] == bytes([color])*3:
            hi -= 3
        # The cycle-balanced raster always consumes at least one triplet.
        if lo == hi:
            lo = 0; hi = 3
        commands += struct.pack('<HBBB', len(pixels), lo//3, (hi-lo)//3, color)
        pixels.extend(mapping[row[x:x+3]] for x in range(lo, hi, 3))
    for offset, left, count, color in struct.iter_unpack('<HBBB', commands):
        restored.extend(bytes([color])*(left*3))
        restored.extend(b''.join(colors[i] for i in pixels[offset:offset+count]))
        restored.extend(bytes([color])*((80-left-count)*3))
    assert restored == raw
    return len(pixels)


def prototype(match):
    d = pickle.loads(zlib.decompress((P / f'{match:02}.bin').read_bytes()))
    reference = ci.capture(match)
    frames = d['frames'][:-1]
    times = [t for t, _ in reference['frames'][:-1]]
    used = set()
    original_pattern = ci.pattern

    def record(bank, tile, row):
        used.add((bank, tile))
        return original_pattern(bank, tile, row)

    ci.pattern = record
    checked = 0; max_framebuffer = 0
    try:
        for t, raw in frames:
            rgb = ci.render(restore(raw))
            expected = reference['frames'][bisect.bisect_right(times, t)-1][1]
            assert rgb == expected, (match, t, 'native state differs from RGB capture')
            max_framebuffer = max(max_framebuffer, cropped_frame(rgb))
            checked += len(rgb)
    finally:
        ci.pattern = original_pattern
    assert d['duration'] == reference['duration']
    # Use the shipped capture's audio; native capture caches can predate APU fixes.
    d['audio'] = reference['audio']

    original_tiles = {key:ci.chr_rom[key[0]*4096+key[1]*16:key[0]*4096+key[1]*16+16] for key in used}
    canonical_tiles = {key:canonical(pattern) for key,pattern in original_tiles.items()}
    patterns = sorted({pattern for pattern,flags in canonical_tiles.values()})
    indices = {v: i for i, v in enumerate(patterns)}
    assert len(patterns) < 16384
    lookup = b''.join(struct.pack('<HH', b*256+t,
        indices[canonical_tiles[b,t][0]] | (canonical_tiles[b,t][1]<<14)) for b, t in sorted(used))
    tiles = b''.join(patterns)
    # First state is absolute, following states contain unsigned byte differences.
    delta = bytearray(); previous = bytes(2345)
    for _, raw in frames:
        delta.extend((v-p)&255 for p, v in zip(previous, raw))
        previous = raw
    variants = []
    sparse = zero_pack(delta)
    assert zero_unpack(sparse) == delta
    for mode, source in ((0, bytes(delta)), (1, sparse)):
        for bits in (9, 10, 11, 12, 13, 14):
            packed = _convert(deflate(source, bits))
            decoded = unpack(packed, len(source))
            assert decoded == source
            variants.append((len(packed)+(1<<bits), bits, mode, packed, len(source)))
    _, bits, mode, packed, source_size = min(variants)
    decoded = unpack(packed, source_size)
    if mode:
        decoded = zero_unpack(decoded)
    previous = bytes(2345)
    for i, (_, raw) in enumerate(frames):
        previous = bytes((p+v)&255 for p, v in zip(previous, decoded[i*2345:(i+1)*2345]))
        assert previous == raw

    # Render again through the serialized dictionary, proving all pattern
    # references and lookup entries survived the new resource format.
    dictionary = dict(struct.iter_unpack('<HH', lookup))
    def replay(bank, tile, row):
        entry = dictionary[bank*256+tile]; index = entry & 16383
        pattern = flipped(tiles[index*16:index*16+16], entry>>14)
        return bytes(((pattern[row]>>bit)&1)|(((pattern[row+8]>>bit)&1)<<1) for bit in range(7,-1,-1))
    ci.pattern = replay
    try:
        for t, raw in frames:
            assert ci.render(restore(raw)) == reference['frames'][bisect.bisect_right(times, t)-1][1]
    finally:
        ci.pattern = original_pattern
    audio = struct.pack('<5H', 10, 0, 0, 0, 0)+encode(d['audio'][frames[0][0]:], None)+bytes(17)
    timing = b''.join(struct.pack('<H', t) for t, _ in frames)
    costs = dict(header=64, patterns=len(tiles), lookup=len(lookup), timing=len(timing),
        audio=len(audio), state_stream=len(packed), state_buffer=2345,
        decoder_history=1<<bits, framebuffer=max_framebuffer, palette=768,
        row_commands=232*5)
    pf_bytes = (R / f'default/playable/PF{match:02}.DAT').stat().st_size
    total = pf_bytes+sum(costs.values())
    report = dict(match=match, frames=len(frames), verified_pixel_bytes=checked,
        patterns_before_mirror_sharing=len(set(original_tiles.values())), patterns_after_mirror_sharing=len(patterns),
        costs=costs, fight_bytes=pf_bytes, total_spi_bytes=total,
        spi_margin=131072-total, codec_window_bits=bits,
        codec_mode=mode, decoded_stream_bytes=source_size,
        codec_variants=[dict(window=1<<b, mode=m, stream=len(p), combined=n) for n,b,m,p,s in variants],
        caveats=['Host prototype only; AVR renderer cost is not measured.',
                 'Cropped framebuffer is single buffered; live update timing/tearing is untested.',
                 'Row records counted in SPI; active raster needs a proven SRAM placement.',
                 'Common data still compressed inside PF; its expansion is not eliminated.',
                 'No extra alignment padding or new renderer flash is included.'])
    # Self-contained offline resource, with metadata describing each section.
    sections = [tiles, lookup, timing, audio, packed]
    header = b'PNI0'+struct.pack('<HHIBBI', len(frames), len(used), len(delta), bits, mode, source_size)
    header += b''.join(struct.pack('<I', len(s)) for s in sections)
    (P / f'{match:02}.pni').write_bytes(header.ljust(64, b'\0')+b''.join(sections))
    (P / f'{match:02}-prototype.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('matches', nargs='*', type=int, default=[11, 8, 0])
    for match in parser.parse_args().matches:
        prototype(match)

