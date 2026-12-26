"""AVR object footprint for the native fight scheduler stages and Mac pose descriptors."""
import json
import os
from pathlib import Path
import subprocess

def main():
    root=Path(__file__).resolve().parents[1]
    kernel=next(p/'kernel' for p in root.parents if (p/'kernel').is_dir())
    avr=os.environ.get('AVR_BIN')
    if not avr and os.name=='nt':
        avr=str(Path(os.environ['LOCALAPPDATA'])/'Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin')
    def tool(name):return str(Path(avr)/(name+('.exe' if os.name=='nt' else ''))) if avr else name
    out=root/'default/native-fight';out.mkdir(parents=True,exist_ok=True)
    obj=out/'fight.o'
    flags=['-mmcu=atmega644','-DF_CPU=28636360UL','-DVIDEO_MODE=1','-DTILE_WIDTH=8',
        '-Os','-Wall','-Wextra','-Werror','-fsigned-char','-ffreestanding','-fomit-frame-pointer',
        '-mcall-prologues','-std=gnu99','-ffunction-sections','-fdata-sections',
        '-I'+str(kernel),'-I'+str(root/'src')]
    subprocess.run([tool('avr-gcc'),*flags,'-c',str(root/'src/PunchOutNativeFight.c'),'-o',str(obj)],check=True)
    size=subprocess.check_output([tool('avr-size'),'-A',str(obj)],text=True)
    sections={line.split()[0]:int(line.split()[1]) for line in size.splitlines() if line.startswith('.')}
    report=dict(avr_object_flash_sections_bytes=sum(n for s,n in sections.items() if s.startswith(('.text','.rodata','.progmem','.data'))),
        static_ram_bytes=sum(n for s,n in sections.items() if s.startswith(('.data','.bss','.noinit'))),
        compiler_flags=flags,scope='Scheduler stages and 580 bytes of pose descriptors only. Excludes input, sequence, contact and reward modules, graphics streams, final link helpers, LTO and stack. Not a final-game flash delta.')
    (out/'budget.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'size.txt').write_text(size)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
