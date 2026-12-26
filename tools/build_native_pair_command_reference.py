#!/usr/bin/env python3
"""Build independent C paired source/command coordinator for AVR comparisons."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from avr_tools import tool
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();bindings[str(path)]=hashlib.sha256(raw).hexdigest();return raw
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    shim=out/'io.c';shim.write_text('#include <uzebox.h>\nvolatile u8 po_epoch,po_native_prepare_open,po_native_source_front;\n');bind(shim)
    names=('PunchOutNativeSourcePair.c','NativeSourcePairBridge.c','NativePairCommands.c','PunchOutNativeDirectRecords.c','PunchOutNativePacket.c','PunchOutNativeDirectRaster.c','PlayableNativeSourceCache.c','PlayableNativeRows.c','NativeSourceWrite22.s')
    sources=[ROOT/'src'/n for n in names]+[ROOT/'kernel/spiram.s',shim]
    from generate_native_pair_segments import generate
    pair=out/'NativeSourcePairSegments.c';pair.write_text(generate())
    sources=[pair if p.name=='PunchOutNativeSourcePair.c' else p for p in sources]
    bind(ROOT/'src/PunchOutNativeSourcePair.c');bind(ROOT/'tools/generate_native_pair_segments.py')
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DSPIRAM_RELAX_GUARD=1','-DPO_NATIVE_ROW_STORAGE=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    objects=[];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        h=out/'compat.h';h.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(h);compat=['-include',str(h)]
    for source in sources:
        bind(source);obj=out/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
        if source.name in ('NativePairCommands.c','NativeSourcePairSegments.c'):extra=[*extra,'-U__AVR__']
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
    roots=('PO_NativeSourceCache_Init','PO_NativeDirectRecords_Init','PO_NativeDirectCommands_Init','PO_NativeDirectCommands_Begin','PO_NativeDirectCommands_Push','PO_NativeDirectCommands_Finish','__data_start','__data_end','__bss_end')
    elf=out/'commands.elf';binary=out/'commands.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-mcall-prologues','-flto','-nostdlib','-Wl,--gc-sections,--relax,-e,'+roots[0]+''.join(',-u,'+n for n in roots[1:]),*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    bind(elf);bind(binary)
    for name in ('PunchOutNativeSourcePair.h','PunchOutNativeSourceCache.h','PunchOutNativeDirectCommands.h','PunchOutNativeDirectRecords.h','PunchOutNativePacket.h','PunchOutNativeDirectRaster.h'):bind(ROOT/'src'/name)
    bind(Path(__file__));bind(ROOT/'tools/avr_tools.py')
    report=dict(passed=True,build_only=True,runtime_verified=False,ship_eligible=False,all_C_Push_emit_probe_fill=True,compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('BUILT independent C pair commands',len(binary.read_bytes()),flush=True)
if __name__=='__main__':main()
