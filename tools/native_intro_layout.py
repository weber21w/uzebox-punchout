"""Assign concrete SPI ranges while leaving each expanded PF at address 32768."""
import json, struct
from pathlib import Path

from native_intro_prototype import P


def allocate(report):
    costs = report['costs']
    regions = [[0, 32768], [32768+report['fight_bytes'], 131072]]
    placed = {'fight': [32768, 32768+report['fight_bytes']]}
    padding = 0
    # Decoder's ring buffer needs page alignment; align it first, then place
    # the remaining blocks in descending size. The bitmap is a worst-frame bound.
    keys = ['header', 'decoder_history']+sorted((k for k in costs if k not in ('header','decoder_history')), key=lambda k:-costs[k])
    for key in keys:
        size = costs[key]
        for hole in regions:
            start = (hole[0]+255)&~255 if key=='decoder_history' else hole[0]
            if start+size <= hole[1]:
                padding += start-hole[0]
                placed[key] = [start, start+size]
                hole[0] = start+size
                break
        else:
            raise AssertionError((report['match'], 'cannot place', key, size, regions))
    spans = sorted((a,b,key) for key,(a,b) in placed.items())
    assert all(a>=0 and b<=131072 and a<b for a,b,key in spans)
    assert all(a[1]<=b[0] for a,b in zip(spans, spans[1:]))
    return dict(ranges=placed, free_bytes=sum(b-a for a,b in regions), padding_bytes=padding)


def image(report, layout):
    from native_intro_prototype import R
    match=report['match'];resource=(P/f'{match:02}.pni').read_bytes()
    sizes=struct.unpack_from('<5I',resource,18)
    payloads={};at=64
    for key,n in zip(('patterns','lookup','timing','audio','state_stream'),sizes):
        payloads[key]=resource[at:at+n];at+=n
    assert at==len(resource)
    payloads['fight']=(R/f'default/playable/PF{match:02}.DAT').read_bytes()
    # Fixed-position header and explicit 32-bit pointers make this an actual
    # loadable SPI image, not just an aggregate budget. PNI1 is experimental.
    keys=('patterns','lookup','timing','audio','state_stream','state_buffer',
          'decoder_history','framebuffer','palette','row_commands','fight')
    header=b'PNI1'+b''.join(struct.pack('<I',layout['ranges'][k][0]) for k in keys)
    header+=resource[4:18]+bytes(2)
    assert len(header)==64
    payloads['header']=header
    output=bytearray(131072)
    for key,data in payloads.items():
        a,b=layout['ranges'][key]
        assert len(data)==b-a,(key,len(data),b-a)
        output[a:b]=data
    for key,data in payloads.items():
        a,b=layout['ranges'][key]
        assert output[a:b]==data
    (P/f'PI{match:02}.DAT').write_bytes(output)


if __name__ == '__main__':
    results=[]
    for path in sorted(P.glob('*-prototype.json')):
        report=json.loads(path.read_text())
        if 'patterns_after_mirror_sharing' not in report:
            continue
        layout=allocate(report)
        image(report,layout)
        (P/f"{report['match']:02}-layout.json").write_text(json.dumps(layout,indent=2)+'\n')
        results.append(dict(match=report['match'],frames=report['frames'],pixels=report['verified_pixel_bytes'],
            spi_bytes=report['total_spi_bytes'],free=layout['free_bytes'],
            tiles=report['patterns_after_mirror_sharing'],framebuffer=report['costs']['framebuffer']))
    print(json.dumps(results,indent=2))
    (P/'summary.json').write_text(json.dumps(results,indent=2)+'\n')
