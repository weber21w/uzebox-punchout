#!/usr/bin/env python3
"""Link the experimental hybrid body with the actual native mixer and font.

This is an isolated ISR component, not a playable target or pacing proof.
The two extra field bytes occupy explicit fixture-only SRAM at0x586/0x587.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from avr_tools import tool
from native_direct_video import sources
from pose_avr_test_cpu import load

ROOT=Path(__file__).resolve().parents[1]
NATIVE=ROOT/'default/training-runtime'
ANCHORS=(216,0,183,12,255)


def build(compiled,out):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    mode=out/'PlayableMode';mode.mkdir(exist_ok=True)
    _,native_symbols=load(NATIVE/'Playable.elf')
    native_symbols.update(po_native_initial_trim=0x800586,po_native_erase_gap=0x800587)
    video=(NATIVE/'PlayableMode/videoMode.s').read_text()
    mixer=(NATIVE/'2a03_inline.s').read_text()
    video,packed,mixer,plan=sources(video,mixer)
    for name in ('videoMode.h','videoMode.def.h'):
        (mode/name).write_bytes((NATIVE/'PlayableMode'/name).read_bytes())
    rows=(Path(compiled)/'mac_rows.inc').read_text()
    original_rows=rows
    def anchor(m):
        color=int(m[1])-0x100
        return 'lds r21,'+str(0x100+ANCHORS.index(color))
    rows,n=re.subn(r'lds r21,(\d+)',anchor,rows)
    (mode/'mac_rows.inc').write_text(rows)
    (mode/'packed_pixels.inc').write_text(packed)
    (mode/'videoMode.s').write_text(video)
    (out/'2a03_inline.s').write_text(mixer)
    macro=(ROOT/'kernel/uzeboxSoundEngineCore.s').read_text()
    macro=macro[macro.index('.macro WAIT '):macro.index('.endm',macro.index('.macro WAIT '))+len('.endm')]
    kernel=(ROOT/'kernel/uzeboxVideoEngineCore.s').read_text()
    hsync=kernel[kernel.index('hsync_pulse:'):kernel.index('.section .text.GetVsyncFlag')]
    source='#include <avr/io.h>\n#include <defines.h>\n'+macro+'\n#include "2a03_inline.s"\n.text\n'+hsync+'\n#include "PlayableMode/videoMode.s"\n'
    (out/'raster.S').write_text(source)
    flags=['-mmcu=atmega644','-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode',
        '-DF_CPU=28636360UL','-DSOUND_MIXER=3','-DAUDIO_OUT_HSYNC_CYCLES=175',
        '-DAUDIO_OUT_VSYNC_CYCLES=66','-DINTRO_LOGO=0','-DUART=0',
        '-I'+str(out),'-I'+str(ROOT/'kernel')]
    subprocess.run([tool('avr-gcc'),*flags,'-c',str(out/'raster.S'),'-o',str(out/'raster.o')],check=True)
    undefined=subprocess.check_output([tool('avr-nm'),'-u',str(out/'raster.o')],text=True)
    aliases={'po_palette','po_commands','po_window','po_ring_lookup','po_crowd_front',
        'po_triplet_meta','po_triplet_mutable','po_command_front'}
    arguments=[]
    for line in undefined.splitlines():
        name=line.split()[-1]
        if name in aliases:continue
        assert name in native_symbols,name
        arguments+=['-Wl,--defsym='+name+'='+hex(native_symbols[name])]
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*arguments,
        '-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),
        '-Wl,-Tdata=0x800590,-Tbss=0x800590,--gc-sections,--undefined=sub_video_realtime,-Map='+str(out/'raster.map'),
        str(out/'raster.o'),'-o',str(out/'raster.elf')],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(out/'raster.elf'),str(out/'raster.bin')],check=True)
    plan.update(component_only=True,runtime_integrated=False,private_first_colors=list(ANCHORS),
        relocated_color_loads=n,original_rows_sha256=hashlib.sha256(original_rows.encode()).hexdigest(),
        rows_sha256=hashlib.sha256(rows.encode()).hexdigest(),
        executable_sha256=hashlib.sha256((out/'raster.elf').read_bytes()).hexdigest())
    (out/'build.json').write_text(json.dumps(plan,indent=2)+'\n')
    return plan


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiled',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(build(a.compiled,a.output),indent=2))


if __name__=='__main__':main()
