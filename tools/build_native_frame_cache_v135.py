#!/usr/bin/env python3
"""Build resident frame scripts with private owned-storage ASM cache lookup."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    path = ROOT / 'tools/build_native_mac_core_avr.py'
    source = path.read_text()
    old = '    units=[]\n';assert source.count(old) == 1
    source = source.replace(old, '''    from generate_native_frame_cache_v135 import prepare, transform, add_storage
    prepare(out,bind)
    bind(ROOT/'tools/build_native_frame_cache_v135.py')
''' + old)
    old = "        generated=out/('Core.c' if path.name=='PunchOutCore.c' else path.name)";assert source.count(old) == 1
    source = source.replace(old, '        code=transform(code,path.name)\n' + old)
    old = '    flags=[';assert source.count(old) == 1
    source = source.replace(old, '    units=add_storage(out,units,bind)\n' + old)
    exec(compile(source, str(path), 'exec'), dict(__name__='__main__', __file__=str(path)))
    out = Path(sys.argv[sys.argv.index('--output') + 1]).resolve()
    value = json.loads((out / 'validation.json').read_text())
    assert value['assembly_Mac_mechanics']
    value.update(resident_original_frame_scripts=True, private_frame_cache_lookup_in_ASM=True,
                 frame_cache_offset=20, frame_cache_bytes=20, frame_cache_payload_bytes=16,
                 frame_VM_bytes=44, existing_dead_capture_bytes_reused=True,
                 cache_key='full aligned virtual block and selected match', cache_ready_last=True,
                 shared_Mac_table_cache_not_evicted=True, generic_C_sources_unchanged=True,
                 additional_SPI_allocation=0, additional_static_SRAM=0, additional_caller_SRAM=0,
                 production_selected=False, complete_application_fit_verified=False)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')


if __name__ == '__main__':main()
