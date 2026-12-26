"""Mac can finish a block recoil without resetting the opponent's stream."""
import json,subprocess
from fuzz_fight_reactions import O,source_digest,stream,value,FIELDS
from nes_fight_reference import NesFight

assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest()
results=[]
for match,seed,frames in ((3,0x504f0000,496),(3,0x504f0001,752),(1,0x504f0001,768)):
    nes=NesFight(match,invincible=True);buttons=stream(seed,frames)
    entry=O/f'entry-mac-only-{match}-{seed}.bin';entry.write_bytes(nes.entry)
    actual=subprocess.check_output([str(O/'replay.exe'),str(match),str(entry)],input=buttons)
    for tick,button in enumerate(buttons,1):
        native=nes.frame(button);port=actual[(tick-1)*2048:tick*2048]
        for name,addresses in FIELDS.items():
            assert value(name,native,addresses)==value(name,port,addresses),(match,tick,name)
        if match==3 and seed==0x504f0000 and tick==37:
            assert native[0x50]==port[0x50]==0x81
            assert native[0x51]==port[0x51]==0x80
            assert native[0x90]==port[0x90]==6
            assert native[0x91]==port[0x91]==0x82
        if match==1 and 638<=tick<=647:
            assert native[0x91]==port[0x91]==0x81
    results.append(dict(match=match,seed=seed,updates=frames))
report=dict(passed=True,cases=results,logical_updates=sum(r['updates'] for r in results),
            mac_only_release_at=37,paired_wait_reset_verified=True,source_sha256=source_digest())
(O/'mac-only-handoff-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
