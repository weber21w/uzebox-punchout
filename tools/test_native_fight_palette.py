#!/usr/bin/env python3
"""Verify native foreground colors against executed original-ROM handoffs."""
import argparse
import hashlib
import json
from pathlib import Path

from capture_native_mac_contexts import live_entry
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles, NES_RGB, rgb_to_uzebox332
from fight_sprite_palette import fight_sprite_palette
from native_port_palette import profile, palette

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    for name in ('test_native_fight_palette.py','native_port_palette.py','fight_sprite_palette.py',
        'capture_native_mac_contexts.py','capture_bout_intros.py','nes_fight_reference.py',
        'mini6502.py','screen_capture.py','extract_presentation_backgrounds.py','extract_palette_profiles.py',
        'probe_128k_handoff_prep.py','probe_128k_round_buffers.py'):
        bind(ROOT/'tools'/name)
    bind(ROOT/'assets/punchout.nes');bind(ROOT/'default/PUNCHOUT.UZE')
    rom=read_ines(ROOT/'assets/punchout.nes');profiles=read_fight_profiles(rom.prg);cases=[]
    for match in range(14):
        memory,cpu=live_entry(match)
        hardware=bytes(v&63 for v in memory.ppu[0x3f10:0x3f20])
        shadow=bytes(v&63 for v in memory[0x490:0x4a0])
        assert hardware==shadow,(match,'Uncommitted handoff palette')
        source=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in hardware)
        expected=bytes(fight_sprite_palette(rom.prg,match))
        assert source==expected,(match,list(source),list(expected))
        projected=profile(match);assert bytes(projected['source_palette'])==source
        mapped=palette(match);blue=projected['colors'][0]
        assert all(mapped[i]==projected['mapping'][source[i]] for i in range(16))
        assert all(mapped[i]!=blue for i in range(16) if i%4 and source[i]!=blue)
        assert all(projected['mapping'][c]==c for c in source if c in projected['colors'])
        entrance=bytes(rgb_to_uzebox332(NES_RGB[v]) for v in profiles[match].masked[16:32])
        changed=[i for i,(old,new) in enumerate(zip(entrance,source)) if old!=new]
        assert changed==([13,14] if match in (3,10) else []),(match,changed)
        if match==10:
            assert entrance[14]==40 and blue==160 and source[14]==mapped[14]==255
            assert source[13:15]==source[1:3] and mapped[13:15]==mapped[1:3]
        (out/f'handoff-{match:02}.palette').write_bytes(hardware);bind(out/f'handoff-{match:02}.palette')
        case=dict(match=match,ROM_sprite_palette=list(hardware),fight_source_palette=list(source),
            port_palette=list(mapped),changed_entrance_slots=changed,
            legacy_atlas_palette=list(projected['colors']),opaque_colors_preserved=True)
        cases.append(case);print('PASS executed fight palette',match,'changed slots',changed,flush=True)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,ship_eligible=False,original_ROM_executed=True,
        profiles=14,sprite_palette_entries=224,post_entry_repairs=False,legacy_atlas_colors_unchanged=True,
        old_opaque_projection_assertion_retained=True,profile10_projection_failure_resolved=True,
        full_native_foreground_verified=False,AVR_full_target_verified=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
