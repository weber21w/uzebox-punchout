"""Compare every ready row's visible pixels with the original atlas row."""
from pathlib import Path
import argparse,json,struct
from build_crowd_assets import descriptors
R=Path(__file__).resolve().parents[1];P=R/'default/playable';O=R/'default/crowd-playable'
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=O);O=parser.parse_args().output
results=[]
for match in range(14):
    original=(P/f'PF{match:02}.DAT').read_bytes();pf=(O/f'PF{match:02}.DAT').read_bytes();cw=(O/f'CW{match:02}.DAT').read_bytes()
    base=struct.unpack_from('<I',original,32)[0]-32768;height=original[12];count=0
    def spi(bank,address,n):
        if bank==3:return cw[address-(65536-len(cw)):address-(65536-len(cw))+n]
        at=bank*65536+address-32768;return pf[at:at+n]
    for pose in range(original[10]):
        off,n=struct.unpack_from('<HH',original,320+pose*4)
        rows=descriptors(original[base+off:base+off+n],height)
        first,last=cw[64+pose*2:66+pose*2]
        pointer,bank=struct.unpack_from('<HB',cw,256+pose*3)
        data=spi(bank,pointer,4*(last-first));assert len(data)==4*(last-first)
        for y,(lo,hi,flags) in enumerate(rows):
            a=lo+256*hi+((flags>>7)<<16)-32768;x=(flags&127)+24
            expected={(x+i,v) for i,v in enumerate(v for b in original[a:a+32] for v in (b>>4,b&15)) if v}
            if first<=y<last:
                a,x,flags=struct.unpack_from('<HBB',data,(y-first)*4)
                pixels=spi(flags>>7,a,flags&63)
                actual={(x+i,v) for i,v in enumerate(v for b in pixels for v in (b>>4,b&15)) if v}
            else:actual=set()
            assert actual==expected,(match,pose,y,sorted(actual^expected)[:8])
            count+=1
    results.append(dict(match=match,rows=count));print(results[-1])
report=dict(passed=True,matches=results,rows=sum(x['rows'] for x in results),pixels_reused=True)
(O/'ready-row-validation.json').write_text(json.dumps(report,indent=2));print(report)
