"""Replay native intro pixels/audio directly from the experimental SPI images."""
import bisect
import hashlib
import json
import struct
import sys
from functools import lru_cache

import native_intro_prototype as native
from prototype_128k_fight import OUTPUT, SOURCE, VirtualPF


def verify(match):
    report = json.loads((OUTPUT / f'{match:02}.json').read_text())
    image = (OUTPUT / f'I{match:02}.bin').read_bytes()
    assert len(image) == 131072
    assert hashlib.sha256(image).hexdigest() == report['intro']['image_sha256']
    regions = report['intro']['regions']
    spans = sorted((r['offset'], r['offset']+r['bytes']) for r in regions.values())
    assert all(0 <= a < b <= 131072 for a, b in spans)
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))

    def read(name):
        r = regions[name]
        return image[r['offset']:r['offset']+r['bytes']]

    pf = (SOURCE / f'PF{match:02}.DAT').read_bytes()
    end = struct.unpack_from('<I', pf, 40)[0]-32768
    assert VirtualPF(read('virtual_fight')).read(0, end) == pf[:end]
    header = read('intro_header')
    frames, keys, delta_bytes, bits, mode, source_bytes = struct.unpack_from('<HHIBBI', header, 4)
    names = ('patterns', 'lookup', 'timing', 'audio', 'state_stream')
    for name, n in zip(names, struct.unpack_from('<5I', header, 18)):
        assert len(read('intro_'+name)) == n
    tiles, lookup, timing, audio, stream = [read('intro_'+name) for name in names]
    assert len(lookup) == keys*4 and len(timing) == frames*2
    dictionary = dict(struct.iter_unpack('<HH', lookup))
    source = native.unpack(stream, source_bytes)
    delta = native.zero_unpack(source) if mode else source
    assert len(delta) == delta_bytes == 2345*frames
    reference = native.ci.capture(match)
    times = [t for t, raw in reference['frames'][:-1]]
    expected_audio = (struct.pack('<5H', 10, 0, 0, 0, 0) +
                      native.encode(reference['audio'][times[0]:], None) + bytes(17))
    assert audio == expected_audio

    @lru_cache(None)
    def pattern(bank, tile, row):
        entry = dictionary[bank*256+tile]
        a = (entry & 16383)*16
        raw = native.flipped(tiles[a:a+16], entry >> 14)
        assert len(raw) == 16
        return bytes(((raw[row] >> bit) & 1) | (((raw[row+8] >> bit) & 1) << 1)
                     for bit in range(7, -1, -1))

    original = native.ci.pattern
    native.ci.pattern = pattern
    previous = bytes(2345)
    maximum = 0
    try:
        for i, (time,) in enumerate(struct.iter_unpack('<H', timing)):
            previous = bytes((a+b) & 255 for a, b in zip(previous, delta[i*2345:(i+1)*2345]))
            rgb = native.ci.render(native.restore(previous))
            assert rgb == reference['frames'][bisect.bisect_right(times, time)-1][1], (match, time)
            maximum = max(maximum, native.cropped_frame(rgb))
    finally:
        native.ci.pattern = original
    assert maximum <= regions['intro_framebuffer']['bytes']
    result = dict(match=match, passed=True, frames=frames, pixel_bytes=frames*240*232,
                  audio_exact=True, free_bytes=report['intro']['free_bytes'])
    (OUTPUT / f'{match:02}-intro-validation.json').write_text(json.dumps(result, indent=2)+'\n')
    print(f'{match:02}: {frames} frames, {result["pixel_bytes"]:,} pixels and audio exact; '
          f'{result["free_bytes"]:,} bytes free', flush=True)
    return result


if __name__ == '__main__':
    results = [verify(match) for match in map(int, sys.argv[1:] or range(14))]
    (OUTPUT / 'intro-validation.json').write_text(json.dumps(results, indent=2)+'\n')
    summary_path = OUTPUT / 'summary.json'
    summary = json.loads(summary_path.read_text())
    summary.update(verified_intro_matches=len(results),
                   verified_intro_frames=sum(r['frames'] for r in results),
                   verified_intro_pixel_bytes=sum(r['pixel_bytes'] for r in results),
                   intro_audio_exact=all(r['audio_exact'] for r in results))
    summary_path.write_text(json.dumps(summary, indent=2)+'\n')
