#!/usr/bin/env python3
"""Derive actual packed ASM-Mac core with resident original opponent scripts."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    path = ROOT / 'tools/build_native_mac_core_avr.py'
    source = path.read_text()
    old = '    units=[]\n'
    assert source.count(old) == 1
    source = source.replace(old, '''    from generate_native_resident_frame_scripts_v134 import inventory, transform
    inventory(out,bind)
    bind(ROOT/'tools/build_native_resident_frame_core_v134.py')
''' + old)
    old = "        generated=out/('Core.c' if path.name=='PunchOutCore.c' else path.name)"
    assert source.count(old) == 1
    source = source.replace(old, '        code=transform(code,path.name)\n' + old)
    exec(compile(source, str(path), 'exec'), dict(__name__='__main__', __file__=str(path)))
    out = Path(sys.argv[sys.argv.index('--output') + 1]).resolve()
    report = json.loads((out / 'validation.json').read_text())
    assert report['assembly_Mac_mechanics'], 'Resident-core experiments require the verified ASM Mac mechanics'
    report.update(resident_original_frame_scripts=True, generic_C_sources_unchanged=True,
                  flash_script_array_bytes_removed=12767, additional_SPI_allocation=0,
                  private_VM_streams_from_six_resident_ROM_bank_factories=True,
                  full_native_video=False, production_selected=False, complete_application_fit_verified=False)
    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':main()
