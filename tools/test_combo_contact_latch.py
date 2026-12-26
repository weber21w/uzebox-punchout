"""A new opening during windup must preserve normal first-hit damage."""
import json,subprocess
from fuzz_fight_reactions import O,source_digest,stream
from nes_fight_reference import NesFight

assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest()
nes=NesFight(1,invincible=True);buttons=stream(0x504f0000,401)
(O/'entry.bin').write_bytes(nes.entry)
actual=subprocess.check_output([str(O/'replay.exe'),'1',str(O/'entry.bin')],input=buttons)
hits=[];last=96
for tick,button in enumerate(buttons,1):
    native=nes.frame(button);port=actual[(tick-1)*2048:tick*2048]
    # The later blocked-punch timer mismatch is a separate saved issue.
    # Check the exact opener state, then damage and contact classification.
    for address in ((0x4a,0x4b,0x398) if tick<=277 else (0x398,)):
        assert native[address]==port[address],(tick,hex(address),native[address],port[address])
    if native[0x398]<last:
        assert native[0x5b]==port[0x5b],('contact latch',tick)
        hits.append(dict(update=tick,damage=last-native[0x398],combo_latch=native[0x5b],remaining=native[0x4b]))
    last=native[0x398]
    if tick==277:
        assert native[0x5b]==port[0x5b]==0
        assert native[0x398]==82 and native[0x4b]==5
report=dict(passed=True,logical_updates=401,timer_and_count_updates=277,
            damage_updates=401,hits=hits,source_sha256=source_digest())
(O/'combo-contact-latch-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
