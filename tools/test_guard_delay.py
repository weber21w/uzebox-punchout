"""Replay Kaiser's block and later attack against the original ROM timer path."""
import json,subprocess
from fuzz_fight_reactions import O,source_digest,stream
from nes_fight_reference import NesFight

assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest()
nes=NesFight(1,invincible=True);buttons=stream(0x504f0000,276)
(O/'entry.bin').write_bytes(nes.entry)
actual=subprocess.check_output([str(O/'replay.exe'),'1',str(O/'entry.bin')],input=buttons)
for tick,button in enumerate(buttons,1):
    native=nes.frame(button);port=actual[(tick-1)*2048:tick*2048]
    for address in (0x4fd,0x4fe,0x4ff,0x343):
        assert native[address]==port[address],(tick,hex(address),native[address],port[address])
    if tick==98:
        assert native[0x90]==port[0x90]==0x86
        assert native[0x4fd]==port[0x4fd]==0
    if tick==195:
        assert native[0x90]==port[0x90]==0x16
        assert native[0x4fd]==port[0x4fd]==0x8c
report=dict(passed=True,logical_updates=276,ram_fields_per_update=4,
            glove_block_clears_delay_at=98,attack_survives_punch_windup_at=195,
            source_sha256=source_digest())
(O/'guard-delay-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
