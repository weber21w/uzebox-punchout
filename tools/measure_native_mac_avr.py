#!/usr/bin/env python3
"""Link a packed native-mechanics flash-budget experiment against the campaign.

Graphics remain the old campaign renderer. Native reads use an unmapped
diagnostic hook unless --native-map is selected. Even with that option the
campaign assets have not been repacked: this ELF MUST NOT ship.
The original binaries and cartridge are never overwritten.
"""
import argparse,ast,hashlib,json,re,subprocess,sys
from pathlib import Path
from avr_tools import tool
from playable_table_source import TABLE_ARRAY
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]
NATIVE={'PunchOut'+v for v in ('MacSequence','Input','NativeContact','NativeRewards','NativeFight','NativeOpponent','NativeCrowd')}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'build/native-mac-avr-budget')
    p.add_argument('--baseline',type=Path,default=ROOT/'build/triplet-campaign-recovery-music-feet')
    p.add_argument('--spi-sequence',action='store_true')
    p.add_argument('--native-fight-vm',action='store_true',help='Use the C frame-path implementation already exercised by native ROM replays')
    p.add_argument('--native-position',action='store_true')
    p.add_argument('--native-map',action='store_true',help='Link the real sparse SPI reader (assets are still diagnostic)')
    p.add_argument('--mac-rows',type=Path,help='Measure a replacement row codebook (descriptor relocation and runtime integration remain unverified)')
    p.add_argument('--native-mac-raster',action='store_true',help='Link the complete nine-byte native raster while retaining the campaign scene raster')
    p.add_argument('--recompile-support',action='store_true',help='Recompile all remaining C support for compiler comparisons; frozen assembly is retained')
    p.add_argument('--trace-legacy-tables',action='store_true',help='Use linker aliases and retained relocations to expose live legacy table references')
    p.add_argument('--native-tile-storage',action='store_true',help='Force-link the native resolver/decoder/real SPI backend; frontend remains diagnostic')
    p.add_argument('--native-pose-deltas',action='store_true',help='Force-link the parent-pose decoder; requires --recompile-support')
    p.add_argument('--native-glyphs',action='store_true',help='Force-link exact strip loading/classification; requires native tile storage')
    p.add_argument('--native-mapper',action='store_true',help='Force-link original sprite-fetch latch transfers; requires native glyphs')
    p.add_argument('--native-row-inputs',action='store_true',help='Force-link semantic glyph/sprite row-key production; requires native glyphs')
    p.add_argument('--native-row-lookup',action='store_true',help='Force-link PN45 SPI lookup and context-based predictor; requires row inputs')
    p.add_argument('--native-row-commands',action='store_true',help='Force-link native command coordinates and one-row raster skew; requires row lookup')
    p.add_argument('--cflag',action='append',default=[]);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);base=a.baseline.resolve()
    # A failed relink must not leave an earlier size report looking current.
    (out/'budget.json').write_text(json.dumps(dict(diagnostic_only=True,ship_eligible=False,status='incomplete'),indent=2)+'\n')
    assert not a.native_mac_raster or a.mac_rows,'Native raster requires its compiled row codebook'
    assert not a.native_pose_deltas or a.recompile_support,'Parent poses require current support C'
    assert not a.native_tile_storage or a.native_map,'Tile storage requires the real native reader'
    assert not a.native_glyphs or a.native_tile_storage,'Glyphs require native tile storage'
    assert not a.native_mapper or a.native_glyphs,'Mapper transfers require native glyphs'
    assert not a.native_row_inputs or a.native_glyphs,'Row inputs require native glyphs'
    assert not a.native_row_lookup or a.native_row_inputs,'Row lookup requires row inputs'
    assert not a.native_row_commands or a.native_row_lookup,'Row commands require row lookup'
    if (out/'avr').exists():
        for path in (out/'avr').glob('*.h'):path.unlink()
        (out/'avr').rmdir()
    subprocess.run([sys.executable,str(ROOT/'tools/probe_native_mac_packed.py'),'--output',str(out)],check=True,stdout=subprocess.DEVNULL)
    # Remove only the generated host compiler shims; AVR needs its real headers.
    (out/'uzebox.h').unlink()
    for path in (out/'avr').glob('*.h'):path.unlink()
    storage=out/'PlayableStorage.h';code=storage.read_text()
    if 'if(a==0x410)a=0x62;' not in code:
        code=code.replace('    u8 result;','    if(a==0x410)a=0x62;\n    u8 result;')
        marker='static __attribute__((noinline)) void PO_PackedWrite(u8 *ram,u16 a,u8 v) {\n'
        assert code.count(marker)==2
        # The host branch already uses PO_PackedIndex; only AVR needs this.
        code=code.replace(marker,marker+'    if(a==0x410)a=0x62;\n',1)
    storage.write_text(code)
    records=json.loads((ROOT/'default/playable/table_records.json').read_text())['symbols']
    units=[];table_aliases={}
    for source in out.glob('*.c'):
        if source.name in ('replay.c','NativeBudgetHooks.c','Playable.c','PlayableStorage.c',
                           'PunchOutNativeTiles.c','PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c','PunchOutNativeMapper.c','PunchOutNativeRow.c',
                           'PunchOutNativeRowStorage.c','PunchOutNativeRowLookup.c','PunchOutNativeRowPredict.c','PunchOutNativeRowCommand.c','PlayableNativeRows.c'):continue
        if source.stem in NATIVE:
            units.append(source);continue
        stem='PunchOutCore' if source.name=='Core.c' else source.stem
        def replace_array(m):
            name=stem+'_'+m[2];assert name in records,name
            address,size=records[name];shape=m[3] if m[3]!='[]' else f'[{size}/sizeof({m[1]})]'
            if a.trace_legacy_tables:
                alias='po_table_ref_'+name
                table_aliases[alias]=dict(name=name,address=address,size=size)
                return f'extern const {m[1]} {alias}{shape};\n#define {m[2]} {alias}'
            return f'#define {m[2]} (*(const {m[1]} (*){shape}){address:#x})'
        code=TABLE_ARRAY.sub(replace_array,source.read_text())
        code=code.replace('pgm_read_byte(','PO_TableByte(').replace('pgm_read_word(','PO_TableWord(').replace('memcpy_P(','PO_TableCopy(')
        source.write_text(code);units.append(source)
    if a.native_tile_storage:
        source=out/'PunchOutNativeTiles.c';source.write_bytes((ROOT/'src/PunchOutNativeTiles.c').read_bytes());units.append(source)
    if a.native_glyphs:
        for name in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c'):
            source=out/name;source.write_bytes((ROOT/'src'/name).read_bytes());units.append(source)
    if a.native_mapper:
        source=out/'PunchOutNativeMapper.c';source.write_bytes((ROOT/'src/PunchOutNativeMapper.c').read_bytes());units.append(source)
    if a.native_row_inputs:
        source=out/'PunchOutNativeRow.c';source.write_bytes((ROOT/'src/PunchOutNativeRow.c').read_bytes());units.append(source)
    if a.native_row_lookup:
        for name in ('PunchOutNativeRowStorage.c','PunchOutNativeRowLookup.c','PunchOutNativeRowPredict.c','PlayableNativeRows.c'):
            source=out/name;source.write_bytes((ROOT/'src'/name).read_bytes());units.append(source)
    if a.native_row_commands:
        source=out/'PunchOutNativeRowCommand.c';source.write_bytes((ROOT/'src/PunchOutNativeRowCommand.c').read_bytes());units.append(source)
    if a.native_tile_storage or a.native_pose_deltas:
        # The frozen baseline includes a copied legacy loader. Native sparse
        # packets require the CURRENT zeroing loader, not that stale include.
        (out/'TripletCrowd.inc').write_bytes((ROOT/'src/TripletCrowd.inc').read_bytes())
    hooks=out/'NativeBudgetHooks.c';hooks.write_text('''#include <uzebox.h>
#include <spiram.h>
u8 po_packed_discarded;
''' + ('' if a.native_map else '''
/* Unmapped diagnostic read; no asset-layout correctness is claimed. */
u8 PO_MacMotionRead(void *context,u8 bank,u16 address){
    (void)context;(void)bank;return SpiRamReadU8(1,address);
}
'''));units.append(hooks)
    if a.native_map:
        path=out/'PlayableStorage.c';path.write_bytes((ROOT/'src/PlayableStorage.c').read_bytes())
        units.append(path)
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text())
    assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=out,K=ROOT/'kernel',sys=sys))
    flags[1:1]=['-I'+str(base),'-I'+str(ROOT/'default/training-runtime'),'-I'+str(ROOT/'src'),
        '-DPO_ROM_MAC_MOTION=1','-fno-tree-switch-conversion','-fno-split-wide-types','-fno-move-loop-invariants']
    flags+=a.cflag
    if a.native_row_lookup:flags+=['-DPO_NATIVE_ROW_STORAGE=1','-DPO_T3_CROWD_SLOT_BYTES=704']
    if a.spi_sequence:flags.append('-DPO_MAC_SEQUENCE_SPI=1')
    if a.native_tile_storage:flags.append('-DPO_NATIVE_TILE_STORAGE=1')
    compiler_version=subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).strip()
    if int(compiler_version.split('.')[0])>=16:
        # In this installed toolchain, freestanding GCC stdint omits AVR's
        # 24-bit aliases while avr-libc pgmspace requires them. Use the exact
        # built-in types in this isolated experiment, without editing libc.
        compat=out/'native_compiler_compat.h'
        compat.write_text('#include <stdint.h>\ntypedef __int24 int24_t;\ntypedef __uint24 uint24_t;\n')
        flags[0:0]=['-include',str(compat)]
    objects=[Path(v) for v in re.findall(r'^LOAD ([^\n]+\.o)$',(base/'Playable.map').read_text(),re.M) if Path(v).is_file() and Path(v).is_relative_to(ROOT)]
    objects=[v for v in objects if not re.sub(r'^\d+-','',v.name).startswith('PunchOut')]
    if a.native_map:
        objects=[v for v in objects if re.sub(r'^\d+-','',v.name)!='PlayableStorage.o']
    if a.recompile_support:
        support={name:ROOT/'kernel'/f'{name}.c' for name in ('uzeboxCore','uzeboxVideoEngine')}
        support.update({name:ROOT/'src'/f'{name}.c' for name in ('PlayableAudio','TripletPose','TripletPublish','TripletMovieSd')})
        for name,path in support.items():
            obj=out/(name+'.o')
            subprocess.run([tool('avr-gcc'),*flags,'-c',str(path),'-o',str(obj)],check=True)
            objects=[obj if re.sub(r'^\d+-','',v.name)==name+'.o' else v for v in objects]
    if a.mac_rows:
        from triplet_video import mixer_source
        mode=out/'PlayableMode';mode.mkdir(exist_ok=True)
        for path in (base/'PlayableMode').iterdir():
            if path.is_file():(mode/path.name).write_bytes(path.read_bytes())
        (mode/'mac_rows.inc').write_bytes(a.mac_rows.read_bytes())
        # The frozen kernel object includes the triplet-specific mixer hook.
        # Falling back to the old SRAM-command hook changes the raster ABI.
        (out/'2a03_inline.s').write_text(mixer_source((ROOT/'default/training-runtime/2a03_inline.s').read_text()))
        if a.native_mac_raster:
            from native_mac_video import sources
            from build_native_mac_video_probe import ANCHORS
            native=ROOT/'default/training-runtime'
            video,packed,mixer,plan=sources((native/'PlayableMode/videoMode.s').read_text(),(native/'2a03_inline.s').read_text())
            # Keep ALL campaign scene/movie code, including its latch hook.
            marker='/* Six-clock pixels, one sequential SPI read for the entire scene.'
            campaign=(mode/'videoMode.s').read_text()
            assert marker in campaign and marker in video
            scene=campaign[campaign.index(marker):]
            video=video[:video.index(marker)]+scene
            (mode/'videoMode.s').write_text(video);(mode/'packed_pixels.inc').write_text(packed)
            (out/'2a03_inline.s').write_text(mixer)
            rows=(mode/'mac_rows.inc').read_text()
            rows=re.sub(r'lds r21,(\d+)',lambda m:'lds r21,'+str(0x100+ANCHORS.index(int(m[1])-0x100)),rows)
            (mode/'mac_rows.inc').write_text(rows)
            (out/'native-raster.json').write_text(json.dumps(dict(plan,
                campaign_scene_tail_sha256=hashlib.sha256(scene.encode()).hexdigest()),indent=2)+'\n')
        source=ROOT/'kernel/uzeboxVideoEngineCore.s';obj=out/'native-videoMode.o'
        assembly_flags=[];i=0
        while i<len(flags):
            if flags[i]=='-include':i+=2;continue
            assembly_flags.append(flags[i]);i+=1
        subprocess.run([tool('avr-gcc'),'-I'+str(out),*assembly_flags,'-x','assembler-with-cpp','-c',str(source),'-o',str(obj)],check=True)
        objects=[obj if re.sub(r'^\d+-','',v.name)=='uzeboxVideoEngineCore.o' else v for v in objects]
    if a.native_position:
        ui=(base/'Playable.c').read_text()
        begin=ui.index('    /* Keep ROM motion;');end=ui.index('\n}\nextern uint8_t PO_DecodePose',begin)
        ui=ui[:begin]+'''    po_mac=PO_NATIVE_MAC_POSE(&core);
    po_mac_x=176-PO_NATIVE_MAC_SCROLL(&core);po_mac_y=0;
    po_mac_color=!core.mac_hearts?134:0;
'''+ui[end:]
        path=out/'Playable.c';path.write_text(ui);obj=out/'Playable.o'
        subprocess.run([tool('avr-gcc'),*flags,'-fno-tree-loop-optimize','-fno-tree-dominator-opts','-c',str(path),'-o',str(obj)],check=True)
        objects=[obj if re.sub(r'^\d+-','',v.name)=='Playable.o' else v for v in objects]
    for unit in units:
        obj=out/(('PunchOutCore' if unit.name=='Core.c' else unit.stem)+'.o')
        subprocess.run([tool('avr-gcc'),*flags,'-c',str(unit),'-o',str(obj)],check=True);objects.append(obj)
    scratch=base/'scratch.ld'
    if a.recompile_support:
        # Newer binutils does not advance '.' past an empty explicitly placed
        # NOLOAD section. Keep the UI after noinit, as the frozen 7.3 link does.
        scratch=out/'scratch.ld'
        scratch.write_text((base/'scratch.ld').read_text().replace(
            '.triplet_ui (NOLOAD)', '.triplet_ui (ADDR(.noinit)+SIZEOF(.noinit)) (NOLOAD)'))
    alias_flags=[]
    if a.trace_legacy_tables:
        alias_flags=['-Wl,--emit-relocs',*['-Wl,--defsym='+name+'='+str(item['address']) for name,item in table_aliases.items()]]
        (out/'table-aliases.json').write_text(json.dumps(table_aliases,indent=2)+'\n')
    if a.native_tile_storage:alias_flags+=['-Wl,-u,PO_NativeTiles_Consume,-u,PO_NativeFight_MacPose']
    if a.native_pose_deltas:alias_flags+=['-Wl,-u,PO_TripletNativePose']
    if a.native_glyphs:alias_flags+=['-Wl,-u,PO_NativeGlyph_Load,-u,PO_NativeGlyph_Select,-u,PO_NativeGlyph_State']
    if a.native_mapper:alias_flags+=['-Wl,-u,PO_NativeMapper_Sprites']
    if a.native_row_inputs:alias_flags+=['-Wl,-u,PO_NativeRow_Key,-u,PO_NativeRow_Foreground']
    if a.native_row_lookup:alias_flags+=['-Wl,-u,PO_NativeRowStorage_Init,-u,PO_NativeRowStorage_Read,-u,PO_NativeRowLookup_Find,-u,PO_NativeRowPredict_BeginStorage,-u,PO_NativeRowPredict_Next']
    if a.native_row_commands:alias_flags+=['-Wl,-u,PO_NativeRowCommand_Build,-u,PO_NativeRowCommand_Record']
    subprocess.run([tool('avr-gcc'),*flags,*alias_flags,'-Wl,--relax,--defsym=__TEXT_REGION_LENGTH__=131072',
        '-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),'-Wl,-T,'+str(scratch),
        '-Wl,-Tdata=0x800590,--gc-sections,-Map='+str(out/'Playable.map'),*map(str,objects),'-o',str(out/'Playable.elf')],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(out/'Playable.elf'),str(out/'Playable.bin')],check=True)
    _,symbols=load(out/'Playable.elf');size=(out/'Playable.bin').stat().st_size
    report=dict(diagnostic_only=True,runtime_verified=False,packaged=False,ship_eligible=False,
        native_spi_mapping_implemented=a.native_map,native_campaign_layout_verified=False,
        native_graphics_integrated=False,
        native_graphics_kernel_integrated=a.native_mac_raster,
        replacement_row_codebook=str(a.mac_rows.resolve()) if a.mac_rows else None,
        replacement_row_codebook_sha256=hashlib.sha256(a.mac_rows.read_bytes()).hexdigest() if a.mac_rows else None,
        support_c_recompiled=a.recompile_support,
        legacy_table_reference_trace=a.trace_legacy_tables,
        native_tile_storage_component_forced=a.native_tile_storage,
        native_pose_delta_component_forced=a.native_pose_deltas,
        native_glyph_components_forced=a.native_glyphs,
        native_mapper_component_forced=a.native_mapper,
        native_row_input_components_forced=a.native_row_inputs,
        native_row_lookup_components_forced=a.native_row_lookup,
        native_row_command_components_forced=a.native_row_commands,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        sequence_reads_spi=a.spi_sequence,legacy_mac_position_removed=a.native_position,
        native_fight_vm=a.native_fight_vm,
        extra_cflags=a.cflag,
        flash=size,flash_budget=61440,flash_over=max(0,size-61440),
        baseline_flash=(base/'Playable.bin').stat().st_size,core_size_unchanged=True,
        heap_start=symbols['__heap_start']&65535,
        stack_top=symbols['__stack']&65535,
        unallocated_stack_address_space=(symbols['__stack']&65535)+1-(symbols['__heap_start']&65535),
        runtime_stack_watermark_verified=False,
        source_sha256={v.name:hashlib.sha256(v.read_bytes()).hexdigest() for v in units},
        elf_sha256=hashlib.sha256((out/'Playable.elf').read_bytes()).hexdigest())
    (out/'budget.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
if __name__=='__main__':main()
