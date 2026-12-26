"""Assemble isolated complete native/triplet rasters with the native mixer.

No game is removed from a playable build: these ELF-only component probes
have no loader or main loop, and are never distributed as cartridges.
"""
import json,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from triplet_video import video_source,mixer_source
from mac_row_compiler import trim_delay_ladders

ROOT=Path(__file__).resolve().parents[1];NATIVE=ROOT/'default/training-runtime'
OUT=ROOT/'build/triplet-video'


def build():
    _,native_symbols=load(NATIVE/'Playable.elf')
    macro=(ROOT/'kernel/uzeboxSoundEngineCore.s').read_text()
    macro=macro[macro.index('.macro WAIT '):macro.index('.endm',macro.index('.macro WAIT '))+len('.endm')]
    kernel=(ROOT/'kernel/uzeboxVideoEngineCore.s').read_text()
    hsync=kernel[kernel.index('hsync_pulse:'):kernel.index('.section .text.GetVsyncFlag')]
    native_video=(NATIVE/'PlayableMode/videoMode.s').read_text()
    video,packed,plan=video_source(native_video)
    flags=['-mmcu=atmega644','-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode',
        '-DF_CPU=28636360UL','-DSOUND_MIXER=3','-DAUDIO_OUT_HSYNC_CYCLES=175',
        '-DAUDIO_OUT_VSYNC_CYCLES=66','-DINTRO_LOGO=0','-DUART=0']
    for variant in ('native','triplet'):
        out=OUT/variant;mode=out/'PlayableMode';mode.mkdir(parents=True,exist_ok=True)
        for name in ('videoMode.h','videoMode.def.h','mac_rows.inc'):
            (mode/name).write_bytes((NATIVE/'PlayableMode'/name).read_bytes())
        if variant=='triplet':
            rows,trim=trim_delay_ladders((mode/'mac_rows.inc').read_text().splitlines())
            (mode/'mac_rows.inc').write_text('\n'.join(rows)+'\n')
            plan['mac_delay_trim']=trim
        (mode/'videoMode.s').write_text(native_video if variant=='native' else video)
        (mode/'packed_pixels.inc').write_text((NATIVE/'PlayableMode/packed_pixels.inc').read_text() if variant=='native' else packed)
        mix=(NATIVE/'2a03_inline.s').read_text()
        (out/'2a03_inline.s').write_text(mix if variant=='native' else mixer_source(mix))
        source='#include <avr/io.h>\n#include <defines.h>\n'+macro+'\n#include "2a03_inline.s"\n.text\n'+hsync+'\n#include "PlayableMode/videoMode.s"\n.global triplet_renderer_end\ntriplet_renderer_end:\n'
        (out/'raster.S').write_text(source)
        subprocess.run([tool('avr-gcc'),*flags,'-I'+str(out),'-I'+str(ROOT/'kernel'),
            '-c',str(out/'raster.S'),'-o',str(out/'raster.o')],check=True)
        objects=[out/'raster.o']
        if variant=='triplet':
            for name in ('TripletPose.c','TripletPublish.c'):
                obj=out/Path(name).with_suffix('.o')
                subprocess.run([tool('avr-gcc'),*flags,'-Os','-I'+str(out),'-I'+str(ROOT/'kernel'),
                    '-c',str(ROOT/'src'/name),'-o',str(obj)],check=True)
                objects.append(obj)
            obj=out/'spiram.o'
            subprocess.run([tool('avr-gcc'),*flags,'-x','assembler-with-cpp','-c',
                str(ROOT/'kernel/spiram.s'),'-o',str(obj)],check=True)
            objects.append(obj)
        subprocess.run([tool('avr-ld'),'-m','avr5','-r',*map(str,objects),'-o',str(out/'combined.o')],check=True)
        undefined=subprocess.check_output([tool('avr-nm'),'-u',str(out/'combined.o')],text=True)
        symbols=dict(native_symbols,po_triplet_meta=0x800580,po_triplet_mutable=0x800583,po_command_front=0x800584)
        arguments=[]
        aliases={'po_palette','po_commands','po_window','po_ring_lookup','po_crowd_front',
            'po_triplet_meta','po_triplet_mutable','po_command_front'}
        for line in undefined.splitlines():
            name=line.split()[-1];assert name in symbols,name
            if variant=='triplet' and name in aliases:continue
            arguments+=['-Wl,--defsym='+name+'='+hex(symbols[name])]
        if variant=='triplet':arguments+=['-Wl,-T,'+str(ROOT/'src/triplet_layout.ld')]
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*arguments,
            '-Wl,-Tdata=0x800590,-Tbss=0x800590,--gc-sections,--undefined=sub_video_realtime,-Map='+str(out/'raster.map'),
            *(['-Wl,--undefined=PO_TripletDecode,--undefined=PO_TripletPublish'] if variant=='triplet' else []),
            str(out/'combined.o'),'-o',str(out/'raster.elf')],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',
            str(out/'raster.elf'),str(out/'raster.bin')],check=True)
        _,symbols=load(out/'raster.elf')
        plan[variant+'_renderer_text_bytes']=symbols['triplet_renderer_end']-symbols['sub_video_realtime']
    (OUT/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    print(json.dumps(plan,indent=2))


if __name__=='__main__':build()
