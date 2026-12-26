"""Verify staged scenery motion, original characters/audio, and package isolation."""
from pathlib import Path
import hashlib,json,struct,zlib
from training_parallax import decode_loop

R=Path(__file__).resolve().parents[1];O=R/'default/training-playable'
before=(R/'default/training-before/PUNCHOUT.UZE' if (R/'default/training-before/PUNCHOUT.UZE').exists()
        else R/'default/crowd-playable/PUNCHOUT.UZE').read_bytes()
after=(O/'PUNCHOUT.UZE').read_bytes()
assert before[:61952]==after[:61952]


def resource(cartridge,index):
    sector,count=struct.unpack_from('<HH',cartridge,61952+8+index*4)
    return cartridge[sector*512:(sector+count)*512]


frames_checked=0
for index in range(114):
    old=resource(before,index);new=resource(after,index)
    if index not in (22,23):
        assert old==new,('unrelated resource changed',index)
        continue
    initial,original,_=decode_loop(old)
    first,frames,pool=decode_loop(new)
    assert first==initial and len(new)<=131072
    assert struct.unpack_from('<HBB',old,8)==struct.unpack_from('<HBB',new,8)
    audio=struct.unpack_from('<H',old,8)[0]
    old_pool=decode_loop(old)[2]
    assert new[audio:old_pool]==old[audio:old_pool]
    for tick,frame in frames:
        character=next((f for t,f in reversed(original) if t<=tick),initial)
        assert frame[152*80:]==character[152*80:]
        for y in range(152):
            phase=(tick//6)%80;shift=phase*(1 if y<124 else 2)%80
            row=first[y*80:(y+1)*80]
            assert frame[y*80:(y+1)*80]==row[shift:]+row[:shift]
        frames_checked+=1
    assert frames[-1]==(484,first)
size=struct.unpack_from('<I',after,8)[0]
assert zlib.crc32(after[512:512+size])==struct.unpack_from('<I',after,334)[0]
report=dict(passed=True,frames_checked=frames_checked,unchanged_resources=112,
    original_character_pixels_and_timing=True,original_music=True,
    independent_layer_offsets=True,loop_exact=True,code_identical=True,
    cartridge_crc_valid=True,sha256=hashlib.sha256(after).hexdigest())
(O/'training-motion-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
