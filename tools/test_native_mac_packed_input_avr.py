#!/usr/bin/env python3
"""Run the original-ROM input suite using actual 816-byte packed AVR RAM.

Reuses every raw input vector and its executed-ROM oracle. The old C adapter's
RAM lvalues are mapped through the authoritative PO_PackedIndex. The assembly
variant uses constant addresses from a checked mechanical transformation.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old,new)

    source = source.replace('PO_NativeMacInput_','PO_NativeMacPackedInput_')
    replace('import random\n','import random\nimport re\n')
    replace('RAM = 0x400','''RAM = 0x400
PHYSICAL = 816


def packed(value):
    return value[:256]+value[0x300:0x400]+value[0x4d0:0x600]''')
    replace("'NativeMacInput.s'","'NativeMacPackedInputABI.s'")
    replace('        bind(path)\n        obj =', '''        bind(path)
        if path.suffix == '.c':
            code = re.sub(r'\\bram\\[([^\\]]+)\\]', r'(*PO_TestPackedRef(ram,\\1))',path.read_text())
            code = '#include "PlayableStorage.h"\\nstatic u8 *PO_TestPackedRef(u8 *r,u16 a){return r+PO_PackedIndex(a); }\\n'+code
            path = out/'PhysicalInput.c'
            path.write_text(code)
            bind(path)
        obj =''')
    replace('            expected = bytes(memory[:SIZE])','            expected = packed(bytes(memory[:SIZE]))')
    replace('            expected = bytes(state)','            expected = packed(bytes(state))')
    source = source.replace('pointer+SIZE','pointer+PHYSICAL')
    replace("b'\\xa5'*(SIZE+32)","b'\\xa5'*(PHYSICAL+32)")
    replace('memory[pointer:pointer+PHYSICAL] = state','memory[pointer:pointer+PHYSICAL] = packed(state)')
    replace('comparable = lambda value: value[:0x100]+value[0x200:]','comparable = lambda value: value')
    replace('        return bytearray(results[1])','''        logical = bytearray(state)
        logical[:256] = results[1][:256]
        logical[0x300:0x400] = results[1][256:512]
        logical[0x4d0:0x600] = results[1][512:]
        return logical''')
    replace('    flash = bind(binary).ljust(65536, b\'\\0\')', '''    assert symbols['PO_Input_Poll'] == symbols['PO_NativeMacPackedInput_Poll']
    assert symbols['PO_Input_SelectFight'] == symbols['PO_NativeMacPackedInput_SelectFight']
    flash = bind(binary).ljust(65536, b'\\0')''')
    replace("diff = next(i for i in (*range(0x100), *range(0x200,SIZE)) if actual[i] != expected[i])",
            "diff = next(i for i in range(PHYSICAL) if actual[i] != expected[i])")
    replace('    for path,digest in bindings.items():', '''    for path in (ROOT/'tools/test_native_mac_packed_input_avr.py',
                 ROOT/'tools/generate_native_mac_packed_input.py',
                 ROOT/'src/NativeMacPackedInputBase.inc',ROOT/'src/NativeMacPackedInput.h',
                 ROOT/'src/NativeMacPackedInput.s',
                 ROOT/'src/NativeMacInput.s',ROOT/'src/PlayableStorage.h'):
        bind(path)
    for path,digest in bindings.items():''')
    replace('                  cases=case_count, executed_ROM_cases=rom_cases,',
            '                  physical_RAM_bytes=PHYSICAL,packed_RAM_layout=True,\n                  existing_input_ABI_aliases_verified=True,\n                  cases=case_count, executed_ROM_cases=rom_cases,')
    return source


if __name__ == '__main__':
    from generate_native_mac_packed_input import generate
    assert (ROOT/'src/NativeMacPackedInputBase.inc').read_text() == generate()
    base = ROOT/'tools/test_native_mac_input_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
