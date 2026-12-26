"""A punch absorbed by positive non-glove defense must not cost a heart."""
import json,subprocess
from fuzz_fight_reactions import O,source_digest,stream,value,FIELDS
from nes_fight_reference import NesFight

assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest()
nes=NesFight(1,invincible=True);buttons=stream(0x504f0001,768)
entry=O/'entry-armored.bin';entry.write_bytes(nes.entry)
actual=subprocess.check_output([str(O/'replay.exe'),'1',str(entry)],input=buttons)
previous=None
for tick,button in enumerate(buttons,1):
    native=nes.frame(button);port=actual[(tick-1)*2048:tick*2048]
    for name,addresses in FIELDS.items():
        assert value(name,native,addresses)==value(name,port,addresses),(tick,name)
    if tick==150:
        assert native[0x75]==5 and native[0xb8]==port[0xb8]==6
        assert native[0x58]==2 and native[0x398]==previous[0x398]
        assert value('hearts',native,FIELDS['hearts'])==[1,8]
        assert value('hearts',port,FIELDS['hearts'])==[1,8]
    previous=native
report=dict(passed=True,logical_updates=768,armor_absorbs_punch_at=150,
            hearts_retained=18,source_sha256=source_digest())
(O/'armored-miss-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
