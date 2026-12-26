#!/usr/bin/env python3
"""Run the joined overlay producer, real SPI and immutable ASM lookup on AVR."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FONT=ROOT/'build/native-solo-mac-font-v71'


def variant(source):
    loc=json.loads((FONT/'locations.json').read_text())
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("ROOT/'build/native-fight-rows-host-v70'", "ROOT/'build/native-fight-rows-overlay-host-v71'")
    replace("assert host['passed'] and host['coverage_audit']",
        "assert host['passed'] and host['solo_Mac_overlay'] and host['all_sampled_rows_resolved']")
    replace("'NativeFightRows.c','NativeMapperBackground.c','NativeMapperSprites.s'",
        "'NativeFightRowsOverlay.c','NativeSoloMacGuard.c','NativeSoloMacLookup.s','NativeMapperBackground.c','NativeMapperSprites.s'")
    replace("sources += [ROOT/'kernel/spiram.s',shim]", "sources += [ROOT/'kernel/spiram.s',shim,FONT/'font.s',FONT/'map.s']")
    replace("        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)",
        f"        '-Wl,--section-start=.native_solo_font={loc['font_base']:#x}',\n"
        f"        '-Wl,--section-start=.native_solo_map={loc['map_base']:#x}',\n"
        f"        '-Wl,--section-start=.native_solo_bridge={loc['bridge_base']:#x}',\n"
        "        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)")
    replace("    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\\0');rng=random.Random(0x4697003)",
        "    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\\0');rng=random.Random(0x4697003)\n"
        "    expected=bind(FONT/'solo.bin');loc=json.loads(bind(FONT/'locations.json'))\n"
        "    assert flash[loc['font_base']:loc['font_end']]==expected[loc['font_base']:loc['font_end']]\n"
        "    assert flash[loc['map_base']:loc['map_base']+loc['map_bytes']]==expected[loc['map_base']:loc['map_base']+loc['map_bytes']]\n"
        "    sizes=subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True)\n"
        "    component_flash_bytes=sum(int(line.split()[1]) for line in sizes.splitlines() if line.split() and line.split()[0] in ('.text','.data','.native_solo_font','.native_solo_map','.native_solo_bridge'))")
    replace('linked_component_text_bytes=binary.stat().st_size,',
        'linked_component_text_bytes=component_flash_bytes,binary_extent_bytes=binary.stat().st_size,')
    replace('complete_native_row_coverage=False,',
        'solo_Mac_overlay=True,complete_sampled_native_row_coverage=True,complete_native_row_coverage=False,')
    replace('    for path,h in bindings.items():assert',
        "    for path in (ROOT/'tools/test_native_fight_rows_overlay_avr.py',ROOT/'src/NativeFightRows.c'):bind(path)\n    for path,h in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT))


if __name__=='__main__':main()
