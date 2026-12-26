"""Buffered punches wait for the original neutral-script handoff."""
import json,subprocess
from fuzz_fight_reactions import O,source_digest,stream
from nes_fight_reference import NesFight

assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest()
nes=NesFight(1,invincible=True);buttons=stream(0x504f0000,410)
entry=O/'entry-handoff.bin';entry.write_bytes(nes.entry)
actual=subprocess.check_output([str(O/'replay.exe'),'1',str(entry)],input=buttons)
handoff=[]
for tick,button in enumerate(buttons,1):
    native=nes.frame(button);port=actual[(tick-1)*2048:tick*2048]
    if 399<=tick<=410:
        for address in (0x50,0x51,0x398):
            assert native[address]==port[address],(tick,hex(address),native[address],port[address])
    if 401<=tick<=404:
        handoff.append(dict(update=tick,input=button,mac_script=port[0x50]))
assert [row['mac_script'] for row in handoff]==[11,0x81,1,11]
assert all(row['input']==0x88 for row in handoff)
report=dict(passed=True,held_followup_preserved=True,handoff=handoff,
            source_sha256=source_digest())
(O/'recovery-handoff-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
