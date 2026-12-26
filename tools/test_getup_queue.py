"""Validate recovery gate and referee queue slots against original fall scripts.

Controlled script test: both fall directions and nine opponent retreat times.
Each update begins with a free draw queue; the original script fills it.
This isolates the queue ownership model from full rendering and input polling.
"""
import hashlib,json
from pathlib import Path
from mini6502 import CPU
R=Path(__file__).resolve().parents[1]
rom=(R/'assets/punchout.nes').read_bytes();prg=rom[16:131088]
base=bytearray(65536);base[0x8000:0xA000]=prg[11*8192:12*8192];base[0xA000:]=prg[13*8192:]
results=[]
for match,fatal in ((1,95),(3,566)):
    native=(R/f'build/mac-mash/native/m{match:02}.ram').read_bytes()
    for retreat in (1,30,73,77,78,79,100,150,250):
        m=bytearray(base);m[:2048]=native[(fatal-1)*2048:fatal*2048]
        first=max(78,retreat)+116;errors=[];compared=0
        for age in range(1,first+9*35):
            m[0x60]=0;m[0xBB]=128 if age<retreat else 0
            c=CPU(m);c.pc=0x8319;c.depth=1;c.push(0x6F);c.push(0xFF)
            for _ in range(20000):
                if c.pc==0x7000:break
                c.step()
            else:raise AssertionError(hex(c.pc))
            if bool(m[0xCF])!=(age>=first-3):
                errors.append(dict(age=age,gate=m[0xCF],expected_gate=age>=first-3))
            # Only model ownership while the count-input gate is open.
            if age>=first-3:
                phase=(age-first)%35
                busy=age>=first and phase in (0,1,13,14,15)
                if bool(m[0x60])!=busy or not m[0xCF]:
                    errors.append(dict(age=age,count=m[0xC1]-153,phase=phase,actual_busy=m[0x60],expected_busy=busy,gate=m[0xCF]))
                compared+=1
        results.append(dict(fall_script=native[(fatal-1)*2048+0x50],retreat_age=retreat,updates=compared,passed=not errors,errors=errors[:5]))
report=dict(passed=all(r['passed'] for r in results),cases=results,rom_sha256=hashlib.sha256(rom).hexdigest(),scope=__doc__.strip())
(R/'build/getup-input/queue-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2));assert report['passed']
