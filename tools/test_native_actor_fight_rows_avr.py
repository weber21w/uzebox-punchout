#!/usr/bin/env python3
"""Run the ASM actor decoder in the actual SPI-backed row coordinator."""
from pathlib import Path
from test_native_assembly_fight_rows_avr import variant as assembly_variant, FONT, EDGE, REFEREE

ROOT = Path(__file__).resolve().parents[1]


def actor_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'NativeFightRowsAssembly.s','NativeFightRowsAssemblyABI.c'",
            "'NativeFightRowsActor.s','NativeActorDecode.s','NativeFightRowsAssemblyABI.c'")
    source=source.replace('PO_NativeFightRows_AssemblyBuild','PO_NativeFightRows_ActorBuild')
    replace('    def edge_hook(pc,clock,registers,memory):', '''    decode_requests=set()
    def edge_hook(pc,clock,registers,memory):
        if pc==symbols['PO_NativeActor_Decode']:
            at=registers[24]|registers[25]<<8
            decode_requests.add((memory[at+23],registers[22]|registers[23]<<8,registers[20],registers[18],registers[16]))''')
    replace('assembly_row_coordinator=True,','assembly_actor_decoder=True,assembly_row_coordinator=True,')
    replace('    for path,h in bindings.items():assert',
        "    requests=out/'decode-requests.json';requests.write_text(json.dumps(sorted(decode_requests),indent=2)+'\\n');bind(requests)\n    for path in (ROOT/'tools/test_native_actor_fight_rows_avr.py',ROOT/'tools/generate_native_actor_rows.py',ROOT/'src/NativeActorDecode.h',ROOT/'src/NativeFightRowsAssembly.s',ROOT/'src/NativeFightRowsActorBase.inc'):bind(path)\n    for path,h in bindings.items():assert")
    return source


def variant(source):
    return actor_variant(assembly_variant(source))


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
