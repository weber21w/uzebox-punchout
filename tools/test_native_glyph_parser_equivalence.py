#!/usr/bin/env python3
"""Require the original glyph entry point to link byte-identically after factoring."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false}\n');bindings={}
    def bind(path):bindings[str(path.resolve())]=hashlib.sha256(path.read_bytes()).hexdigest()
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    shim=out/'reader.c';shim.write_text('#include "PunchOutNativeGlyph.h"\nu8 PO_NativeGlyph_Read(u16 at){return *(volatile const u8 *)(0x600+at);}\n')
    old=ROOT/'build/native-glyph-baseline-v53/PunchOutNativeGlyph.c';new=ROOT/'src/PunchOutNativeGlyph.c'
    cases=[]
    for lto in (False,True):
        binaries=[]
        for name,source in (('old',old),('new',new)):
            elf=out/f'{name}-{int(lto)}.elf';binary=elf.with_suffix('.bin')
            subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',
                *(['-flto'] if lto else []),'-I'+str(out),'-I'+str(ROOT/'src'),'-nostdlib',
                '-Wl,--gc-sections,--relax,-u,PO_NativeGlyph_Select,-e,PO_NativeGlyph_Select',
                str(source),str(shim),'-lgcc','-o',str(elf)],check=True)
            subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
            binaries.append(binary.read_bytes());bind(elf);bind(binary)
        assert binaries[0]==binaries[1],('Legacy glyph parser changed',lto)
        cases.append(dict(LTO=lto,text_bytes=len(binaries[0]),sha256=hashlib.sha256(binaries[0]).hexdigest()))
    for path in (old,new,ROOT/'src/PunchOutNativeGlyphSelect.inc',ROOT/'src/PunchOutNativeGlyph.h',Path(__file__),shim,out/'uzebox.h'):bind(path)
    result=dict(passed=True,component_only=True,ship_eligible=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        legacy_linked_binary_byte_identical=True,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS original glyph parser binaries unchanged',cases,flush=True)


if __name__=='__main__':main()
