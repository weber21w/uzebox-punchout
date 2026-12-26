#!/usr/bin/env python3
"""Join native cached FG64 Fill with real compact-plan command preparation."""
from pathlib import Path
from build_native_fight_plan_avr import variant as plan_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=plan_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    source=source.replace(',-u,PO_NativeDirectCommands_PushReference','')
    replace('    compiler=subprocess.check_output', '''    import re
    def placed_c(name,section):
        original=bind(ROOT/'src'/name).decode()
        pattern=r'(?m)^(static )?((?:u8|u16|u32) [A-Za-z_]\\w*\\([^;{]*\\)\\{)'
        generated,count=re.subn(pattern,lambda m:(m[1] or '')+'__attribute__((section("'+section+'")'+('' if m[1] else ',noinline')+')) '+m[2],original)
        assert count,name
        path=out/name;path.write_text(generated);bind(path);return path
    # Keep all calibrated drawing addresses fixed. Only generic preparation
    # code uses the available gaps; no font or source data is relocated.
    # The source-derived resident variant keeps the old producer but checks
    # all PT52 segments when protecting writable staging/snapshot storage.
    placed_c('NativeForegroundRowsResidentBase.inc','.native_fg_fill')
    bind(ROOT/'src/NativeForegroundPacketGuard.inc')
    cached=placed_c('NativeForegroundRowsResidentCached.c','.native_fg_fill')
    fixed=placed_c('PunchOutNativeForegroundFixed.c','.native_fg_init')
    prepare=placed_c('NativeFightPrepare.c','.native_fg_key')
    sources=[cached if p.name=='PunchOutNativeForegroundRows.c' else p for p in sources]
    sources += [fixed,prepare,ROOT/'src/NativeForegroundVectorReadABI.c',ROOT/'src/NativeForegroundKeyABI.c']
    for name,section in (('NativeForegroundVectorFind.s','.native_fg_asm'),
        ('NativeForegroundFixedDecode.s','.native_fg_asm'),('NativeForegroundVectorReadSPI.s','.native_fg_asm'),
        ('NativeForegroundCacheCheck.s','.native_fg_init'),('NativeForegroundEvents.s','.native_fg_event'),
        ('NativeForegroundKey.s','.native_fg_fill'),('NativeForegroundKeyFast.s','.native_fg_asm')):
        original=bind(ROOT/'src'/name).decode()
        generated=re.sub(r'(?m)^\\.section \\.text[^\\n]*', '.section '+section+',"ax",@progbits',original)
        generated=re.sub(r'(?m)^\\.text[ \\t]*$', '.section '+section+',"ax",@progbits',generated)
        path=out/name;path.write_text(generated);bind(path)
        if name!='NativeForegroundKey.s':sources.append(path)
    abi.write_text(abi.read_text()+'#include "NativeFightPrepare.h"\\n_Static_assert(sizeof(PO_NativeFightPrepare)==21,"prepare ABI");\\n')
    bind(ROOT/'tools/build_native_fight_prepare_avr.py');bind(ROOT/'src/NativeFightPrepare.h')
    compiler=subprocess.check_output''')
    replace("        if path.name=='PunchOutNativeDirectCommands.c':extra=",
        "        if path.name=='NativeForegroundVectorFind.s':extra=[*extra,'-DPO_NativeForegroundVector_FinishChecked=PO_NativeForegroundFixed_Finish']\n        if path.name=='PunchOutNativeDirectCommands.c':extra=")
    replace('-u,PO_TableReset','-u,PO_TableReset,-u,PO_NativeForegroundFixed_Init,-u,PO_NativeFightPrepare_Run')
    replace("        '-Wl,--section-start=.native_plan_reference=0xb980',",
        "        '-Wl,--section-start=.native_fg_asm=0xb970,--section-start=.native_fg_init=0xc9c0,--section-start=.native_fg_key=0xe50c,--section-start=.native_fg_fill=0xee10,--section-start=.native_fg_event=0x9540',")
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
