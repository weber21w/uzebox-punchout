"""Independently replay serialized PNI0 files, including palette and tile flags."""
import bisect, hashlib, json, struct
from functools import lru_cache
import native_intro_prototype as p
from native_intro_layout import allocate


def verify(match):
    blob=(p.P/f'{match:02}.pni').read_bytes()
    assert blob[:4]==b'PNI0'
    frames, keys, delta_bytes, bits, mode, source_bytes=struct.unpack_from('<HHIBBI',blob,4)
    sizes=struct.unpack_from('<5I',blob,18)
    sections=[];at=64
    for n in sizes:
        sections.append(blob[at:at+n]);at+=n
    assert at==len(blob)
    tiles, lookup, timing, audio, stream=sections
    assert len(lookup)==keys*4 and len(timing)==frames*2
    dictionary=dict(struct.iter_unpack('<HH',lookup))
    source=p.unpack(stream,source_bytes)
    delta=p.zero_unpack(source) if mode else source
    assert len(delta)==delta_bytes==2345*frames
    reference=p.ci.capture(match)
    times=[t for t,raw in reference['frames'][:-1]]
    assert audio==struct.pack('<5H',10,0,0,0,0)+p.encode(reference['audio'][times[0]:],None)+bytes(17)
    @lru_cache(None)
    def pattern(bank,tile,row):
        entry=dictionary[bank*256+tile];a=(entry&16383)*16
        assert a+16<=len(tiles)
        raw=p.flipped(tiles[a:a+16],entry>>14)
        return bytes(((raw[row]>>bit)&1)|(((raw[row+8]>>bit)&1)<<1) for bit in range(7,-1,-1))
    original=p.ci.pattern;p.ci.pattern=pattern
    previous=bytes(2345);maximum=0
    try:
        for i,(time,) in enumerate(struct.iter_unpack('<H',timing)):
            previous=bytes((a+b)&255 for a,b in zip(previous,delta[i*2345:(i+1)*2345]))
            rgb=p.ci.render(p.restore(previous))
            assert rgb==reference['frames'][bisect.bisect_right(times,time)-1][1],(match,time)
            maximum=max(maximum,p.cropped_frame(rgb))
    finally:
        p.ci.pattern=original
    report=json.loads((p.P/f'{match:02}-prototype.json').read_text())
    assert maximum==report['costs']['framebuffer']
    layout=allocate(report)
    result=dict(passed=True,match=match,frames=frames,pixel_bytes=frames*240*232,
        audio_verified=True,resource_sha256=hashlib.sha256(blob).hexdigest(),
        spi_free_bytes=layout['free_bytes'])
    (p.P/f'{match:02}-validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(match,frames,'frames, all pixels/audio exact, SPI free',layout['free_bytes'],flush=True)


if __name__=='__main__':
    import sys
    for match in map(int,sys.argv[1:] or range(14)):
        verify(match)
