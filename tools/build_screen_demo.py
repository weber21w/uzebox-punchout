"""Build and budget the standalone 240-pixel title/result preview in default/."""
from pathlib import Path
import argparse
import json
import os
import struct
import subprocess
import zlib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--kernel', type=Path)
    args = parser.parse_args()
    root = args.project_root.resolve()
    kernel = args.kernel or next(p / 'kernel' for p in root.parents if (p / 'kernel').is_dir())
    out = root / 'default/screens'
    out.mkdir(parents=True, exist_ok=True)
    avr = os.environ.get('AVR_BIN')
    if not avr and os.name == 'nt':
        avr = str(Path(os.environ['LOCALAPPDATA']) / 'Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin')
    def tool(name):
        return str(Path(avr) / (name + ('.exe' if os.name == 'nt' else ''))) if avr else name
    flags = ['-mmcu=atmega644', '-DF_CPU=28636360UL', '-Os', '-std=gnu99', '-Wall',
             '-fsigned-char', '-ffunction-sections', '-fdata-sections', '-fno-toplevel-reorder',
             '-DVIDEO_MODE=1', '-DTILE_WIDTH=8', '-DINTRO_LOGO=0', '-DNO_EEPROM_FORMAT=1', '-DSOUND_MIXER=1',
             '-DENABLE_MIXER=1', '-DSOUND_CHANNEL_5_ENABLE=0', '-DUART=0',
             '-I' + str(kernel), '-I' + str(out)]
    sources = [kernel / n for n in ('uzeboxVideoEngineCore.s', 'uzeboxCore.c',
               'uzeboxSoundEngineCore.s', 'uzeboxSoundEngine.c', 'uzeboxVideoEngine.c')]
    sources += [root / 'src/ScreenDemo.c']
    objects = []
    for source in sources:
        obj = out / (source.stem + '.o')
        objects.append(str(obj))
        extra = ['-x', 'assembler-with-cpp'] if source.suffix == '.s' else []
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(source), '-o', str(obj)], check=True)
    elf, binary = out / 'Screens.elf', out / 'Screens.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Wl,--gc-sections,-Map=' + str(out / 'Screens.map'),
                    *objects, '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', '-R', '.eeprom', str(elf), str(binary)], check=True)
    size = subprocess.check_output([tool('avr-size'), '-A', str(elf)], text=True)
    sections = {}
    for line in size.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0].startswith('.'):
            sections[parts[0]] = int(parts[1])
    flash = sections.get('.text', 0) + sections.get('.data', 0)
    ram = sections.get('.data', 0) + sections.get('.bss', 0) + sections.get('.noinit', 0)
    data = binary.read_bytes()
    assert len(data) == flash and flash <= 61440 and ram < 4096
    header = bytearray(512)
    header[:7] = b'UZEBOX\x01'
    struct.pack_into('<IH', header, 8, len(data), 2026)
    title = b'PunchOut Title & Results'
    header[14:14 + len(title)] = title
    description = b'Start: select. Up/Down: choose. B: back. Left/Right: gallery.'
    header[339:339 + len(description)] = description
    struct.pack_into('<I', header, 334, zlib.crc32(data))
    uze = root / 'default/SCREENS.UZE'
    uze.write_bytes(header + data)
    assets = json.loads((out / 'assets.json').read_text())
    asset_flash = sum(assets[k] for k in ('flash_tile_bytes', 'flash_map_bytes', 'flash_offsets_bytes', 'flash_font_map_bytes'))
    budget = dict(preview_flash_bytes=flash, preview_static_ram_bytes=ram,
                  preview_flash_free_bytes=61440 - flash,
                  asset_flash_bytes=asset_flash, kernel_and_preview_code_bytes=flash - asset_flash,
                  packed_4bpp_resource_bytes=sum(assets[k] for k in ('packed_tile_bytes', 'packed_map_bytes', 'packed_palette_bytes')),
                  note='Standalone mode-1 preview. Free space excludes fight logic, fight renderer, music, and full game flow. Packed resources are measured exports; they are not consumed by this preview.')
    (out / 'budget.json').write_text(json.dumps(budget, indent=2) + '\n')
    print(json.dumps(budget, indent=2))
    print(uze)


if __name__ == '__main__':
    main()
