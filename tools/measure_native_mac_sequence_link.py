#!/usr/bin/env python3
"""Compare isolated packed Mac-stage links after dropping the C reference.

This is a flash budget experiment, not runtime proof for a complete cartridge.
First reproduce the bound dual-target binary to attest all input objects.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or expected==digest,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest
        return raw

    prepared=json.loads(bind(args.prepared/'validation.json'));assert prepared['passed']
    assert prepared['complete_assembly_Mac_sequence']
    assert prepared['compiler']==subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    for path,digest in prepared['source_bindings'].items():bind(path,digest)
    objects=[args.prepared/(name+'.o') for name in ('NativeMacPackedInputABI','NativePackedMacSequenceFrame',
        'NativePackedMacSequence','PunchOutInput','PunchOutMacSequence','PunchOutNativeFight',
        'PlayableStorage','TrainingRow','CrowdBlend','spiram','io')]
    for path in objects:bind(path)

    def link(name,items,entry,roots):
        elf=args.output/(name+'.elf');binary=args.output/(name+'.bin')
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-flto','-nostdlib',
            '-Wl,--relax,--gc-sections,-e,'+entry+''.join(',-u,'+root for root in roots),
            *map(str,items),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
        sections={}
        for line in subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True).splitlines():
            row=line.split()
            if len(row)==3 and row[0].startswith('.'):sections[row[0]]=int(row[1])
        bind(elf);raw=bind(binary)
        assert not sections.get('.eeprom',0)
        return dict(text=sections['.text'],data=sections['.data'],bss=sections['.bss'],
                    flash=sections['.text']+sections['.data'],binary_sha256=hashlib.sha256(raw).hexdigest())

    dual=link('dual',objects,'PO_NativePackedMacSequence_MacFrame',
        ('PO_CFight_MacFrame','PO_ReferenceInput_Poll','PO_Input_Poll','PO_TableReset','PO_TableByte','PO_MacSequence_Frame'))
    assert bind(args.output/'dual.bin')==bind(args.prepared/'movement.bin')
    source=ROOT/'src/NativePackedMacFrame.s';obj=args.output/'NativePackedMacFrame.o'
    bind(source)
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-x','assembler-with-cpp','-c',str(source),'-o',str(obj)],check=True)
    bind(obj)
    roots=('PO_Input_Poll','PO_TableReset','PO_TableByte')
    baseline=[path for path in objects if path.stem not in ('NativePackedMacSequenceFrame','NativePackedMacSequence')]+[obj]
    original=link('C-sequence',baseline,'PO_NativePackedMac_Frame',roots)
    assembly=link('ASM-sequence',objects,'PO_NativePackedMacSequence_MacFrame',roots)
    bind(Path(__file__))
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=prepared['compiler'],dispatch_trace=prepared['dispatch_trace'],
        dual_binary_reproduced=True,dual=dual,C_sequence_stage=original,ASM_sequence_stage=assembly,
        flash_reduction=original['flash']-assembly['flash'],
        complete_target_fit_verified=False,dead_stripped_links_runtime_verified=False,
        source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS stage flash experiment',json.dumps({key:value for key,value in result.items() if key!='source_bindings'}))


if __name__=='__main__':main()
