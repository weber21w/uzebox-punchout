"""Build a runnable 240x224 mode-3 fight-core test, without final fight art."""
from pathlib import Path
import argparse
import json
import os
import struct
import subprocess
import zlib


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    args = p.parse_args()
    root = args.project_root.resolve()
    kernel = next(q / 'kernel' for q in root.parents if (q / 'kernel').is_dir())
    out = root / 'default/core-test'
    out.mkdir(parents=True, exist_ok=True)
    avr = os.environ.get('AVR_BIN')
    if not avr and os.name == 'nt':
        avr = str(Path(os.environ['LOCALAPPDATA']) / 'Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin')
    def tool(name):
        return str(Path(avr) / (name + ('.exe' if os.name == 'nt' else ''))) if avr else name
    chr_rom = (root / 'assets/punchout.nes').read_bytes()[131088:]
    tiles = bytearray()
    for glyph in [255, *range(11, 37), *range(1, 11), None, None]:
        if glyph is not None:
            rows = [chr_rom[glyph * 16 + y] | chr_rom[glyph * 16 + y + 8] for y in range(8)]
        elif len(tiles) // 64 == 37:
            rows = [0, 0x20, 0x30, 0x38, 0x30, 0x20, 0, 0]
        else:
            rows = [0, 0, 0x7E, 0x7E, 0x7E, 0x7E, 0, 0]
        tiles.extend(255 if row & (0x80 >> x) else 0 for row in rows for x in range(8))
    (out / 'core_font.h').write_text('#include <avr/pgmspace.h>\nstatic const unsigned char core_font[] PROGMEM = {\n' + ','.join(map(str, tiles)) + '\n};\n')
    flags = ['-mmcu=atmega644', '-DF_CPU=28636360UL', '-Os', '-std=gnu99',
             '-fsigned-char', '-ffreestanding', '-fomit-frame-pointer', '-mcall-prologues',
             '-ffunction-sections', '-fdata-sections', '-flto', '-DPO_DIAGNOSTICS=0',
             '-DVIDEO_MODE=3', '-DINTRO_LOGO=0', '-DNO_EEPROM_FORMAT=1', '-DSOUND_MIXER=2', '-DUART=0',
             # Null hook body: 135 HSYNC / 68 early-return cycles, including RET.
             # Defaults 62/62 give 141/76 and stretch each rendered row by 6.
             '-DNULL_MIXER_SYNC0_WAIT=54', '-DNULL_MIXER_HSYNC_WAIT=64',
             '-DMAX_SPRITES=0', '-DRAM_TILES_COUNT=0', '-DSPRITES_AUTO_PROCESS=0', '-DRTLIST_ENABLE=0',
             '-I' + str(kernel), '-I' + str(root / 'src'), '-I' + str(out)]
    sources = [kernel / n for n in ('uzeboxVideoEngineCore.s', 'uzeboxCore.c',
               'uzeboxSoundEngineCore.s', 'uzeboxVideoEngine.c')]
    sources += [s for s in (root / 'src').glob('PunchOut*.c') if s.name != 'PunchOutRenderStub.c']
    sources += [root / 'src/FightCoreDemo.c']
    objects = []
    for source in sources:
        obj = out / (source.stem + '.o')
        objects.append(str(obj))
        extra = ['-x', 'assembler-with-cpp'] if source.suffix == '.s' else []
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(source), '-o', str(obj)], check=True)
    elf, binary = out / 'CoreTest.elf', out / 'CoreTest.bin'
    subprocess.run([tool('avr-gcc'), *flags, '-Wl,--gc-sections,-Map=' + str(out / 'CoreTest.map'), *objects, '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', '-R', '.eeprom', str(elf), str(binary)], check=True)
    size = subprocess.check_output([tool('avr-size'), '-A', str(elf)], text=True)
    sections = {}
    for line in size.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0].startswith('.'):
            sections[parts[0]] = int(parts[1])
    flash = sections.get('.text', 0) + sections.get('.data', 0)
    ram = sum(sections.get(s, 0) for s in ('.data', '.bss', '.noinit'))
    data = binary.read_bytes()
    report = dict(flash_bytes=flash, static_ram_bytes=ram, flash_free_bytes=61440-flash,
                  ram_before_stack_bytes=4096-ram, resolution=[240,224], video_mode=3,
                  scope='Runnable provisional fight-core HUD. No final fight/title art, sound, or EEPROM progression.')
    (out / 'budget.json').write_text(json.dumps(report, indent=2) + '\n')
    (out / 'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'), '-n', str(elf)], text=True))
    print(json.dumps(report, indent=2))
    assert len(data) == flash and flash <= 61440 and ram < 4096, 'Firmware does not fit'
    header = bytearray(512)
    header[:7] = b'UZEBOX\x01'
    struct.pack_into('<IH', header, 8, len(data), 2026)
    title = b'PunchOut Fight Core Test'
    header[14:14 + len(title)] = title
    struct.pack_into('<I', header, 334, zlib.crc32(data))
    (root / 'default/CORETEST.UZE').write_bytes(header + data)


if __name__ == '__main__':
    main()

