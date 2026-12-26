"""Build the realtime demo with AVR GCC without a make/shell dependency."""
from pathlib import Path
import os,subprocess,sys
root=Path(__file__).resolve().parents[1]
kernel=next(p/'kernel' for p in root.parents if (p/'kernel').is_dir())
avr=Path(os.environ.get('AVR_BIN','C:/Program Files (x86)/Atmel/Studio/7.0/toolchain/avr8/avr8-gnu-toolchain/bin'))
out=root/'default/realtime'
flags=['-mmcu=atmega644','-DF_CPU=28636360UL','-Os','-std=gnu99','-gdwarf-2','-Wall','-fsigned-char','-ffunction-sections','-fdata-sections','-fno-toplevel-reorder']
flags+=['-D'+s for s in ['VIDEO_MODE=0','VIDEO_MODE_PATH=RealtimeMode','TILE_WIDTH=8','INTRO_LOGO=0','NO_EEPROM_FORMAT=1','SOUND_MIXER=1','ENABLE_MIXER=1','SOUND_CHANNEL_5_ENABLE=0','UART=0']]
flags+=['-I'+str(p) for p in [kernel,root/'src',out]]
sources=[kernel/n for n in ['uzeboxVideoEngineCore.s','uzeboxCore.c','uzeboxSoundEngineCore.s','uzeboxSoundEngine.c','uzeboxVideoEngine.c','spiram.s','bootlib.s']]+[root/'src/RealtimeDemo.c']
objs=[]
for src in sources:
    obj=out/(src.stem+'.o');objs.append(str(obj))
    extra=['-x','assembler-with-cpp'] if src.suffix=='.s' else []
    subprocess.run([str(avr/'avr-gcc.exe'),*flags,*extra,'-c',str(src),'-o',str(obj)],check=True)
subprocess.run([str(avr/'avr-gcc.exe'),'-mmcu=atmega644','-Wl,--gc-sections,-Map='+str(out/'Realtime.map'),*objs,'-o',str(out/'Realtime.elf')],check=True)
subprocess.run([str(avr/'avr-objcopy.exe'),'-O','binary','-R','.eeprom',str(out/'Realtime.elf'),str(out/'Realtime.bin')],check=True)
subprocess.run([str(avr/'avr-size.exe'),'-C','--mcu=atmega644',str(out/'Realtime.elf')],check=True)
subprocess.run([sys.executable,str(root/'tools/package_realtime_demo.py')],check=True)
