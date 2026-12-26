"""A one-update release must not rearm the consumed B button."""
import json,subprocess
from fuzz_fight_reactions import O,source_digest,stream,value,FIELDS
from nes_fight_reference import NesFight

assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest()
nes=NesFight(0,invincible=True);buttons=stream(0x504f0001,768)
entry=O/'entry-punch-release.bin';entry.write_bytes(nes.entry)
actual=subprocess.check_output([str(O/'replay.exe'),'0',str(entry)],input=buttons)
for tick,button in enumerate(buttons,1):
    native=nes.frame(button);port=actual[(tick-1)*2048:tick*2048]
    for name,addresses in FIELDS.items():
        assert value(name,native,addresses)==value(name,port,addresses),(tick,name)
    if 499<=tick<=510:
        assert native[0xd6:0xd8]==port[0xd6:0xd8],('B history',tick)
    if 502<=tick<=504:
        assert native[0x50]==port[0x50]==1
assert buttons[498:505]==bytes((64,0,64,64,64,64,0))
report=dict(passed=True,logical_updates=768,one_update_release_at=500,
            repeat_press_rejected_at=502,source_sha256=source_digest())
(O/'punch-release-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
