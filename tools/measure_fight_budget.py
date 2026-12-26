"""Link the existing fight scaffold without video/audio to measure its footprint.

This is a size probe, not runnable Uzebox firmware. A successful AVR link does
not imply the result fits the hardware or the 60 KiB application region.
"""
from pathlib import Path
import argparse
import json
import os
import subprocess


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--compact', action='store_true', help='Omit display-only diagnostic snapshots')
    p.add_argument('--lto', action='store_true', help='Measure link-time optimization with observable frame output')
    args = p.parse_args()
    root = args.project_root.resolve()
    kernel = next(q / 'kernel' for q in root.parents if (q / 'kernel').is_dir())
    out = root / ('default/logic-budget' + ('-compact' if args.compact else '') + ('-lto' if args.lto else ''))
    out.mkdir(parents=True, exist_ok=True)
    avr = os.environ.get('AVR_BIN')
    if not avr and os.name == 'nt':
        avr = str(Path(os.environ['LOCALAPPDATA']) / 'Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin')
    def tool(name):
        return str(Path(avr) / (name + ('.exe' if os.name == 'nt' else ''))) if avr else name
    (out / 'main.c').write_text('#include "PunchOutCore.h"\n'
        'static PunchOutCore core; static PunchOutRenderState frame; volatile u8 buttons; volatile u8 match_request = 255;\n'
        '__attribute__((noinline)) static void consume(void *p){__asm__ __volatile__("" : : "r"(p) : "memory");}\n'
        'int main(void){PO_Init(&core);for(;;){if(match_request<PO_MATCH_COUNT){PO_StartMatch(&core,match_request);match_request=255;}PO_SetInput(&core,buttons);PO_Frame(&core,&frame);consume(&frame);}}\n')
    sources = [s for s in (root / 'src').glob('PunchOut*.c') if s.name != 'PunchOutRenderStub.c'] + [out / 'main.c']
    objects = []
    flags = ['-mmcu=atmega644', '-DF_CPU=28636360UL', '-DVIDEO_MODE=1', '-DTILE_WIDTH=8',
             '-Os', '-fsigned-char', '-ffreestanding', '-fomit-frame-pointer', '-mcall-prologues',
             '-std=gnu99', '-ffunction-sections', '-fdata-sections', '-I' + str(root / 'src'), '-I' + str(kernel)]
    flags += ['-DPO_DIAGNOSTICS=' + ('0' if args.compact else '1')]
    if args.lto:
        flags += ['-flto']
    for source in sources:
        obj = out / (source.stem + '.o')
        objects.append(str(obj))
        subprocess.run([tool('avr-gcc'), *flags, '-c', str(source), '-o', str(obj)], check=True)
    elf = out / 'Logic.elf'
    subprocess.run([tool('avr-gcc'), *flags, '-Wl,--gc-sections,-Map=' + str(out / 'Logic.map'),
                    *objects, '-o', str(elf)], check=True)
    size = subprocess.check_output([tool('avr-size'), '-A', str(elf)], text=True)
    sections = {}
    for line in size.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0].startswith('.'):
            sections[parts[0]] = int(parts[1])
    flash = sections.get('.text', 0) + sections.get('.data', 0)
    ram = sections.get('.data', 0) + sections.get('.bss', 0) + sections.get('.noinit', 0)
    report = dict(fight_scaffold_flash_bytes=flash, fight_scaffold_static_ram_bytes=ram,
                  application_limit=61440, application_overflow_bytes=max(0, flash - 61440),
                  fits_application=flash <= 61440, compiler_flags=flags, diagnostics=not args.compact, lto=args.lto,
                  scope='Existing PO_Init/PO_SetInput/PO_Frame path, with linked tables; diagnostic snapshot configuration recorded above. All 14 regular match starts are reachable; frame output is observable even with LTO. No video kernel, sound, screen assets, stack allowance, or game shell. Not runnable firmware.')
    (out / 'budget.json').write_text(json.dumps(report, indent=2) + '\n')
    (out / 'size.txt').write_text(size)
    (out / 'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'), '--print-size', '--size-sort', str(elf)], text=True))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
