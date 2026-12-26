#!/usr/bin/env python3
"""Connect the exact full-field renderer to the paired source ownership ABI."""
from pathlib import Path
from build_native_table_byte_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]

def pair_runner():
    s=(ROOT/'src/NativeFightEvents.c').read_text()
    s=s.replace('#include "NativeFightEvents.h"','#include "NativeFightEvents.h"\n#include "PunchOutNativeSourcePair.h"')
    s=s.replace('active(u8 epoch)','active(u8 epoch,u8 owner)')
    s=s.replace('PO_NativeSourceCache_Epoch()==epoch;', 'PO_NativeSourceCache_Epoch()==epoch && PO_NativeSourcePair_Front()==owner;')
    s=s.replace('sizeof(*commands->cache),sizeof(*commands->cache->records)', 'sizeof(PO_NativeSourcePair),sizeof(*commands->cache->records)')
    old='u8 capacity=commands->capacity,epoch=PO_NativeSourceCache_Epoch();';assert s.count(old)==1
    s=s.replace(old,old+'\n    u8 owner=PO_NativeSourcePair_Front();\n    if(owner>1 || job->buffer!=(owner^1))return 0;')
    s=s.replace('active(epoch)','active(epoch,owner)')
    return s

def pair_init():
    s=(ROOT/'src/NativeFightStreamInit.c').read_text()
    s=s.replace('#include "NativeFightPlan.h"','#include "NativeFightPlan.h"\n#include "PunchOutNativeSourcePair.h"')
    s=s.replace('alias(to,sizeof(*to),cache,sizeof(*cache))','alias(to,sizeof(*to),cache,sizeof(PO_NativeSourcePair))')
    s=s.replace('alias(foreground,sizeof(*foreground),cache,sizeof(*cache))','alias(foreground,sizeof(*foreground),cache,sizeof(PO_NativeSourcePair))')
    s=s.replace('buffer>1 ||','buffer>1 || PO_NativeSourcePair_Front()>1 || buffer!=(PO_NativeSourcePair_Front()^1) ||')
    s=s.replace('triple(raw+8)!=cache->pixels || triple(raw+11)!=cache->tags ||', 'triple(raw+8)!=((PO_NativeSourcePair*)cache)->pixels[0] || triple(raw+11)!=((PO_NativeSourcePair*)cache)->tags[0] ||')
    return s

def variant(source):
    source=previous(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    from build_native_paired_renderer_avr import pair_runner,pair_init
    from generate_native_pair_segments import generate as pair_segments
    pair_source=out/'NativeSourcePairSegments.c';pair_source.write_text(pair_segments())
    pair_run=out/'NativeFightEvents.c';pair_run.write_text(pair_runner())
    pair_plan=out/'NativeFightStreamInit.c';pair_plan.write_text(pair_init())
    replacements={'PunchOutNativeSourceCache.c':pair_source,
        'PunchOutNativeDirectCommands.c':ROOT/'src/NativePairCommands.c',
        'NativeDirectCommandPush.s':ROOT/'src/NativePairCommandPush.s',
        'NativeDirectCommandPushABI.c':ROOT/'src/NativePairCommandPushABI.c',
        'NativeFightEvents.c':pair_run,'NativeFightStreamInit.c':pair_plan}
    sources=[replacements.get(p.name,p) for p in sources]
    owner_check=out/'NativeSourcePairIsCurrent.s';owner_check.write_text(bind(ROOT/'src/NativeSourcePairIsCurrent.s').decode().replace('.text.PO_NativeSourcePair_IsCurrent','.native_pair_owner'))
    publisher=out/'PlayableNativePairCommands.c';publisher.write_text(bind(ROOT/'src/PlayableNativePairCommands.c').decode().replace('u8 PO_NativeDirectCommands_Publish(', '__attribute__((section(".native_pair_publish"),noinline)) u8 PO_NativeDirectCommands_Publish('))
    sources += [ROOT/'src/NativeSourcePairBridge.c',owner_check,publisher]
    shim.write_text(shim.read_text()+'\\nvolatile u8 po_native_source_front,po_native_initial_trim,po_native_erase_gap;\\nvolatile u16 po_command_front;\\n')
    bind(ROOT/'src/PunchOutNativeSourcePair.c');bind(ROOT/'tools/generate_native_pair_segments.py')
    bind(ROOT/'src/NativeFightEvents.c');bind(ROOT/'src/NativeFightStreamInit.c');bind(ROOT/'src/PunchOutNativeSourcePair.h');bind(ROOT/'tools/build_native_paired_renderer_avr.py')
    compiler=subprocess.check_output''')
    source=source.replace("if path.name=='PunchOutNativeDirectCommands.c':extra=", "if path.name=='NativePairCommands.c':extra=")
    old="'-mmcu=atmega644','-Os','-flto'";assert source.count(old)==1
    source=source.replace(old,"'-mmcu=atmega644','-Os','-mcall-prologues','-flto'")
    old="'-flto','-nostdlib',";assert source.count(old)==1
    source=source.replace(old,"'-flto','-nostdlib','-Wl,-Map,'+str(out/'rows.map'),")
    old='-u,PO_NativeFightEvents_Run';assert source.count(old)==1
    source=source.replace(old,old+',-u,PO_NativeDirectCommands_Publish')
    old="        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)"
    assert source.count(old)==1
    source=source.replace(old,"        '-Wl,--section-start=.native_pair_owner=0x7148,--section-start=.native_pair_publish=0x7f1a,--section-start=.native_pair_segments='+('0xfca0' if '16.1' in compiler else '0x6dd0'),\n"+old)
    old='    for path,h in bindings.items():assert';assert source.count(old)==2
    source=source.replace(old,'''    from audit_native_row_memo_fit import elf_sections
    cc='gcc16' if '16.1' in compiler else 'avr'
    actual=elf_sections(bind(elf));reference=elf_sections(bind(ROOT/f'build/native-table-byte-{cc}-v102/rows.elf'))
    graphic_names=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
    for name in graphic_names:assert actual[name]==reference[name],name
    from build_native_row_memo_packed import map_sections
    placed=map_sections(out/'rows.map');ranges=sorted((s['load_address'],s['load_address']+s['bytes']) for s in placed)
    assert all(0<=lo<hi<=65536 for lo,hi in ranges) and all(a[1]<=b[0] for a,b in zip(ranges,ranges[1:])),ranges
    fit=out/'fit.json';fit.write_text(json.dumps(dict(passed=True,component_only=True,all_eight_graphics_sections_exact=True,all_flash_ranges_nonoverlapping=True,allocated_flash_bytes=sum(s['bytes'] for s in placed),sections=placed),indent=2)+'\\n');bind(fit)
    bind(ROOT/'tools/audit_native_row_memo_fit.py');bind(ROOT/'tools/build_native_row_memo_packed.py');bind(out/'rows.map')
'''+old,1)
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
