#!/usr/bin/env python3
"""Link the PN54 live foreground/metadata/immutable-command prototype."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
from avr_tools import tool
from generate_native_independent_storage import generate as metadata_storage
from generate_native_immutable_foreground import generate as foreground_storage
from generate_native_table_storage import generate as table_storage
from build_native_table_byte_avr import FONT,EDGE,REFEREE
from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"build_only":true,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or d==h,path
        assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    def write(name,source):
        path=out/name;path.write_text(source);bind(path);return path
    stub=write('uzebox.h','#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=write('io.c','''#include <uzebox.h>
volatile u8 po_epoch,po_opponent,po_error,po_native_prepare_open,po_native_source_front;
volatile u16 po_command_front;
volatile u8 po_native_initial_trim,po_native_erase_gap;
u8 PO_NativeSourcePair_Front(void){return po_native_source_front;}
''')
    glyph=bind(ROOT/'src/PunchOutNativeGlyphExtend.c').decode();begin=glyph.index('#define GLYPH_READ');end=glyph.index('#include "PunchOutNativeGlyphSelect.inc"')+len('#include "PunchOutNativeGlyphSelect.inc"')
    glyph=write('NativeGlyphAsmExtend.c',glyph[:begin]+'extern u16 PO_NativeGlyph_SelectExtensionAsm(PO_NativeGlyph*);\n#define select_extension PO_NativeGlyph_SelectExtensionAsm'+glyph[end:])
    meta=write('NativeIndependentStorage.c',metadata_storage());tables=write('NativeTableStorage.c',table_storage())
    def placed_c(name,source,section):
        pattern=r'(?m)^(static )?((?:u8|u16|u32) [A-Za-z_]\w*\([^;{]*\)\{)'
        generated,count=re.subn(pattern,lambda m:(m[1] or '')+'__attribute__((section("'+section+'")'+('' if m[1] else ',noinline')+')) '+m[2],source);assert count,name
        return write(name,generated)
    fg=placed_c('NativeForegroundImmutable.c',foreground_storage(),'.native_fg_init')
    rows=placed_c('NativeForegroundRowsSRAM.c',bind(ROOT/'src/NativeForegroundRowsSRAM.c').decode(),'.native_fg_fill')
    command_text=bind(ROOT/'src/NativeImmutableCommands.c').decode()
    for name in ('Begin','Finish'):
        signature='u8 PO_NativeImmutableCommands_'+name+'(';assert command_text.count(signature)==1
        command_text=command_text.replace(signature,'__attribute__((noinline)) '+signature)
    command_source=write('NativeImmutableCommands.c',command_text)
    sources=[ROOT/'src'/n for n in (
        'NativeImmutableFight.c','NativeImmutableSources.c','NativeImmutableCommands.c','PlayableNativeImmutableCommands.c',
        'NativeImmutableAddress.s','NativeImmutableCommandPush.s','NativeImmutableCommandEmit.s','NativeIndependentReference.c','NativeIndependentDecode.s',
        'NativeFightRowsClassReuse.s','NativeClassReuse.s','NativeActorAdmission.s','NativeActorFind.s','NativeActorRow.s','NativeActorDecode.s',
        'NativeFieldBands.s','NativeFieldForeground.s','NativeFieldForegroundAdmission.s',
        'NativeFightEdgeLookup.s','NativeRefereeGuard.c','NativeRefereeLookup.s','NativeRefereeClip.s','NativeFightGlyphMemo.s',
        'NativeSoloMacPhysical.c','NativeSoloMacLookup.s','NativeMapperBackground.c','NativeMapperSprites.s',
        'PunchOutNativeGlyphState.c','NativeGlyphSelectLeaf.s','NativeGlyphLoad.s','PlayableNativeGlyphExtend.c',
        'PunchOutNativeTiles.c','NativeRowForegroundSupport.c','NativeRowForeground.s','NativeRowLookup.s',
        'PlayableNativeRows.c','PlayableNativeSourceCache.c','NativeSourceWrite22.s','NativeTableByte.s',
        'NativeForegroundVectorReadABI.c','NativeForegroundKeyABI.c')]
    for name,section in (('NativeForegroundVectorFind.s','.native_fg_asm'),('NativeForegroundFixedDecode.s','.native_fg_asm'),('NativeForegroundVectorReadSPI.s','.native_fg_asm'),('NativeForegroundKeyFast.s','.native_fg_asm'),('NativeForegroundEvents.s','.native_fg_event')):
        text=bind(ROOT/'src'/name).decode();text=re.sub(r'(?m)^\.section \.text[^\n]*','.section '+section+',"ax",@progbits',text)
        sources.append(write(name,text))
    sources += [glyph,meta,tables,fg,rows,shim,ROOT/'kernel/spiram.s',FONT/'font.s',FONT/'map.s',EDGE/'font.s',EDGE/'map.s',REFEREE/'font.s',REFEREE/'map.s']
    sources=[command_source if source.name=='NativeImmutableCommands.c' else source for source in sources]
    version=subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).strip();compat=[]
    if int(version.split('.')[0])>=16:
        compat=['-include',str(write('compat.h','#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n'))]
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-fno-inline-functions-called-once',
        '-DPO_NATIVE_TILE_STORAGE=1','-DPO_NATIVE_ROW_STORAGE=1','-DPO_T3_CROWD_SLOT_BYTES=704','-DPO_ROM_MAC_MOTION=1','-DSPIRAM_RELAX_GUARD=1',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];objects=[]
    for source in sources:
        bind(source);prefix='ref_' if source.parent==REFEREE else 'edge_' if source.parent==EDGE else 'solo_' if source.parent==FONT else ''
        obj=out/(prefix+source.stem+'.o');assert obj not in objects,obj;extra=['-x','assembler-with-cpp'] if source.suffix=='.s' else compat
        if source.name=='NativeForegroundVectorFind.s':extra += ['-DPO_NativeForegroundVector_FinishChecked=PO_NativeForegroundFixed_Finish']
        if source.name=='NativeActorDecode.s':extra += ['-DPO_NativeRowPredict_DecodeStorage=PO_NativeIndependent_Decode']
        if source.name=='NativeImmutableSources.c':extra += ['-DPO_NativeImmutableSources_Address=PO_NativeImmutableSources_AddressUnused']
        if source.name=='NativeImmutableCommands.c':extra += ['-DPO_NativeImmutableCommands_Push=PO_NativeImmutableCommands_PushUnused']
        if source.name=='NativeIndependentReference.c':extra += ['-DPO_NativeIndependent_Decode=PO_NativeIndependent_DecodeUnused']
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
    elf=out/'renderer.elf';binary=out/'renderer.bin'
    roots=['PO_NativeImmutableFight_Run','PO_NativeImmutableSources_Init','PO_NativeForegroundImmutable_Init','PO_NativeDirectMetadata_Init',
        'PO_NativeImmutableCommands_Init','PO_NativeImmutableCommands_Publish','PO_TableReset','__data_start','__data_end','__bss_end']
    sections=dict(native_solo_font=0x8000,native_solo_map=0xd000,native_solo_bridge=0x7144,native_edge_font=0x7200,native_edge_map=0xe800,
        native_referee_font=0x9600,native_referee_map=0xc000,native_referee_bridge=0x7e80,native_fg_asm=0xb970,native_fg_init=0xc9c0,native_fg_fill=0xee10,native_fg_event=0x9540,native_fg_key=0xe50c)
    command=[tool('avr-gcc'),'-mmcu=atmega644','-Os','-mcall-prologues','-flto','-fno-inline-functions-called-once','-nostdlib','-Wl,--gc-sections,--relax,-e,PO_NativeImmutableFight_Run,-Map,'+str(out/'renderer.map')]
    command += ['-Wl,-u,'+n for n in roots]+['-Wl,--section-start=.'+n+'='+hex(at) for n,at in sections.items()]+list(map(str,objects))+['-lc','-lgcc','-o',str(elf)]
    (out/'link-command.json').write_text(json.dumps(command,indent=2)+'\n');bind(out/'link-command.json')
    result=subprocess.run(command,capture_output=True,text=True);(out/'link.log').write_text(result.stdout+result.stderr);assert not result.returncode,(result.returncode,result.stderr)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    actual=elf_sections(bind(elf));cc='gcc16' if int(version.split('.')[0])>=16 else 'avr';reference=elf_sections(bind(ROOT/f'build/native-table-byte-{cc}-v102/rows.elf'))
    graphic_names=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
    for n in graphic_names:assert actual[n]==reference[n],n
    placed=map_sections(out/'renderer.map');spans=sorted((r['load_address'],r['load_address']+r['bytes'],r['name']) for r in placed)
    assert all(0<=lo<hi<=65536 for lo,hi,n in spans) and all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),spans
    for path in (binary,out/'renderer.map',out/'link.log',Path(__file__),ROOT/'tools/generate_native_independent_storage.py',ROOT/'tools/generate_native_immutable_foreground.py',ROOT/'tools/generate_native_table_storage.py',ROOT/'src/PunchOutNativeRowStorage.c',ROOT/'src/PunchOutNativeForegroundFixed.c',ROOT/'src/PlayableStorage.c',ROOT/'src/NativeForegroundRowsSRAM.h',ROOT/'src/NativeImmutableFight.h',ROOT/'src/NativeFightRowsClassReuseBase.inc',ROOT/'src/NativeFieldBandBase.inc',ROOT/'src/NativeDirectCommandEmit.s',ROOT/'src/NativeImmutableSources.h',ROOT/'src/NativeImmutableCommands.h',ROOT/'src/NativeIndependent.h',ROOT/'src/NativeGlyphSelectLeaf.s',ROOT/'src/NativeSoloMacGuard.c',ROOT/'src/PunchOutNativeGlyphSelect.inc',ROOT/'tools/audit_native_row_memo_fit.py',ROOT/'tools/build_native_row_memo_packed.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,build_only=True,runtime_verified=False,ship_eligible=False,compiler=version,all_eight_calibrated_graphics_sections_exact=True,all_flash_ranges_nonoverlapping=True,allocated_flash_bytes=sum(r['bytes'] for r in placed),sections=placed,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('BUILT immutable live renderer',version,'flash',result['allocated_flash_bytes'],flush=True)
if __name__=='__main__':main()
