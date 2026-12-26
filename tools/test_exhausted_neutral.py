"""Exhaustion owns $BC, the neutral handoff, and opponent pattern four."""
import json,subprocess
from fuzz_fight_reactions import O,source_digest,stream,value,FIELDS
from nes_fight_reference import NesFight

assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest()
cases=[]
for seed,loss,release in ((0x504f0000,472,497),(0x504f0001,728,753)):
    nes=NesFight(3,invincible=True);buttons=stream(seed,1024)
    entry=O/f'entry-exhausted-{seed:08x}.bin';entry.write_bytes(nes.entry)
    actual=subprocess.check_output([str(O/'replay.exe'),'3',str(entry)],input=buttons)
    for tick,button in enumerate(buttons,1):
        native=nes.frame(button);port=actual[(tick-1)*2048:tick*2048]
        for name,addresses in FIELDS.items():
            assert value(name,native,addresses)==value(name,port,addresses),(seed,tick,name)
        assert native[0xbc]==port[0xbc],('exhaustion flag',seed,tick)
        if tick==loss:
            assert native[0xbc]==0 and native[0x36]==port[0x36]==4
        if tick==release:
            assert native[0x50]==port[0x50]==0x82
        if tick==release+1:
            assert native[0x50]==port[0x50]==2
        if tick==release+2:
            assert native[0x90]==port[0x90]==0x15
    cases.append(dict(seed=seed,updates=1024,last_heart_lost_at=loss,exhausted_handoff_at=release))
report=dict(passed=True,cases=cases,logical_updates=2048,source_sha256=source_digest())
(O/'exhausted-neutral-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
