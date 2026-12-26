#!/usr/bin/env python3
"""Build real row traversal, compact staging and source-cache/command consumer."""
from pathlib import Path
from test_native_traversal_fight_rows_avr import variant as rows_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=rows_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    compiler=subprocess.check_output', '''    sources=[path for path in sources if path.name!='NativePairCommands.c']
    shim.write_text(shim.read_text().replace('u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}',''))
    abi=out/'plan_abi.c'
    abi.write_text('#include "NativeFightPlan.h"\\n_Static_assert(sizeof(PO_NativeFightPlan)==13,"plan ABI");\\n')
    commands=out/'PunchOutNativeDirectCommands.c'
    original=bind(ROOT/'src/PunchOutNativeDirectCommands.c').decode()
    signature='u8 PO_NativeDirectCommands_Push('
    assert original.count(signature)==1
    commands.write_text(original.replace(signature,'__attribute__((section(".native_plan_reference"),noinline)) '+signature))
    sources += [ROOT/'src'/name for name in ('NativeFightTraversal.c','NativeFightPlan.c',
        'PunchOutNativeSourceCache.c','PunchOutNativeDirectRecords.c','PunchOutNativePacket.c',
        'PlayableNativeSourceCache.c','NativeSourceWrite22.s','PunchOutNativeDirectCommands.c',
        'PunchOutNativeDirectRaster.c','NativeDirectCommandEmit.s','NativeSourceProbe.s',
        'NativeDirectCommandPush.s','NativeDirectCommandPushABI.c','PunchOutNativeForegroundRows.c')]
    sources=[commands if path.name=='PunchOutNativeDirectCommands.c' else path for path in sources]
    sources.append(abi)
    compiler=subprocess.check_output''')
    replace("extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat",
        "extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat\n        if path.name=='PunchOutNativeDirectCommands.c':extra=[*extra,'-DPO_NativeDirectCommands_Push=PO_NativeDirectCommands_PushReference']")
    roots=['PO_NativeFightPlan_Init','PO_NativeFightPlan_Stage','PO_NativeFightPlan_Consume',
        'PO_NativeDirectRecords_Init','PO_NativeSourceCache_Init','PO_NativeDirectCommands_Init',
        'PO_NativeDirectCommands_Begin','PO_NativeDirectCommands_PushReference','PO_NativeDirectCommands_Finish']
    replace('-u,PO_TableReset','-u,PO_TableReset'+''.join(',-u,'+name for name in roots))
    replace("        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)",
        "        '-Wl,--section-start=.native_plan_reference=0xb980',\n        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)")
    replace('    program,symbols=load(elf);', '''    for path in (elf,binary,stub,shim,abi,Path(__file__),ROOT/'tools/build_native_fight_plan_avr.py',ROOT/'src/NativeFightRowsTraversalBase.inc',ROOT/'src/NativeFightTraversal.h',ROOT/'src/NativeFightPlan.h'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    (out/'validation.json').write_text(json.dumps(dict(passed=True,build_only=True,runtime_verified=False,
        ship_eligible=False,compiler=compiler,source_bindings=bindings),indent=2)+'\\n')
    print('BUILT complete plan consumer',compiler,flush=True)
    return
    program,symbols=load(elf);''')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
