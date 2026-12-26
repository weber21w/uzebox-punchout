"""Link the original campaign against TMI6 entrances; measure real budgets.

This does not publish or claim a verified full-game cartridge.
"""
import argparse,ast,hashlib,json,re,subprocess,sys
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from triplet_movie_raster import source as movie_raster
import probe_128k_round_scanout as probe

ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'build/triplet-ui-budget'
SOURCE=ROOT/'default/training-runtime';OUT=ROOT/'build/triplet-movie-ui'


def transform():
    code=(BASE/'Playable.c').read_text()
    code=code.replace('static sdc_struct_t fs UI_STORAGE;','#define fs (*(sdc_struct_t *)(po_lines+384))')
    code=code.replace('static uint8_t po_buffered UI_STORAGE;','volatile uint8_t po_buffered UI_STORAGE;')
    code=code.replace('static uint8_t po_spi_banks UI_STORAGE,po_fast_ready UI_STORAGE;','static uint8_t po_spi_banks UI_STORAGE;')
    code=code.replace('fs.bufp=sector;{uint8_t error=FS_Init(&fs);if(error)fail(10+error);}PORTD|=', 'PORTD|=',1)
    code=code.replace('po_page!=1 && !resident_intro() && !po_buffered','po_page!=1 && !po_buffered')
    # Clear before audio too: a late publication can leave only a few blank
    # lines. Audio may then straddle the next raster, whose flag must remain
    # eligible for this update's publication rather than being discarded.
    assert code.count('if(po_page==1)ClearVsyncFlag();')==1
    code=code.replace('if(po_page==1)ClearVsyncFlag();','')
    code=code.replace('WaitVsync(1);PO_AudioService();uint16_t now=',
        'WaitVsync(1);if(po_page==1)ClearVsyncFlag();PO_AudioService();uint16_t now=',1)
    code=code.replace('#include "TripletFightLoad.inc"','#include "TripletMovieFightLoad.inc"')
    code=code.replace('static void resource_open(uint8_t index){',
        'extern volatile uint8_t po_buffered;\nstatic void movie_preserve(uint16_t,uint16_t,uint16_t);\nstatic void resource_open(uint8_t index){',1)
    code=code.replace('    while(left){\n        SpiRamWriteFrom(bank,to,sector,512);',
        '    while(left){\n        if(po_buffered==1 && bank==1){movie_preserve(to,0,1280);movie_preserve(to,0xe000,6272);movie_preserve(to,0xfc80,448);}\n        SpiRamWriteFrom(bank,to,sector,512);',1)
    begin=code.index('/* Byte-aligned LZ tokens.');end=code.index('/* Copy a prepacked name strip;',begin)
    code=code[:begin]+'''static uint8_t resident_intro(void){return po_buffered==3;}
static uint8_t anim_byte(void){return anim_raw();}
static uint16_t anim_word(void){uint16_t v=anim_byte();return v|((uint16_t)anim_byte()<<8);}
'''+code[end:]
    begin=code.index('static void scene_animate(void){');end=code.index('#include "TripletMovieFightLoad.inc"',begin)
    code=code[:begin]+'''static void scene_animate(void){
    if(po_age<po_anim_due)return;
    uint8_t *pixels=sector+384;
    for(;;){
        uint16_t to=anim_word();
        if(to==65531){
            core.ram[512+19]=po_epoch-1;
            while(TrainingRow(core.ram+512)!=160)PO_AudioService();
            po_anim-=(uint8_t)-po_anim_index;po_anim_index=0;
            ClearVsyncFlag();WaitVsync(1);continue;
        }
        if(to==65532){po_anim=0;return;}
        if(to==65534){scene_start();return;}
        if(to==65533){anim_rewind();po_age=0;po_anim_due=anim_word();return;}
        if(to==65535){po_anim_due=anim_word();return;}
        uint8_t n=anim_byte();uint16_t from=anim_word();scene_payload(from,pixels,n);
        if(to&32768)memcpy(po_palette+(to&32767),pixels,n);
        else{uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(po_scene_bank,to,pixels,n);}while(epoch!=po_epoch);}
    }
}

'''+code[end:]
    begin=code.index('    if(next<2){');end=code.index('    if(next==2){',begin)
    code=code[:begin]+'    if(next<2){load_opponent();return;}\n'+code[end:]
    begin=code.index('    resource_open(index);',code.index('static void show_scene('))
    end=code.index('    if(dword(sector)!=0x32435350UL)',begin)
    code=code[:begin]+'''    if((uint8_t)(index-82)<14 || po_buffered==2){movie_load(index);return;}
    movie_fs_init();resource_open(index);
'''+code[end:]
    code=code.replace("po_buffered=sector[260]=='D';po_buffer_ready=0;",'po_buffered=0;')
    begin=code.index('    uint16_t history=word(sector+258);');end=code.index('    resource_load(bytes,scene_base());',begin)
    code=code[:begin]+'    po_scene_bank=0;anim_rewind();\n'+code[end:]
    begin=code.index('    if(po_buffered){\n        memset(ring_last,255,25);');end=code.index('    if(po_anim)po_anim_due=anim_word();',begin)
    code=code[:begin]+code[end:]
    code=code.replace('uint8_t compact=resident_intro() || po_buffered;po_loading=0;po_enabled=1;SetRenderingParameters(compact?32:16,compact?192:(uint8_t)(po_scene-22)<2?1:232);',
        'po_loading=0;po_enabled=1;SetRenderingParameters(16,(uint8_t)(po_scene-22)<2?1:232);')
    code=code.replace('if(resident_intro()){intro_prefetch();continue;}','')
    begin=code.index('#ifdef PO_COMPACT_HUD\n            if(po_buffered){');end=code.index('#endif',begin)+len('#endif')
    code=code[:begin]+code[end:]
    decl='''#define tmi_error po_error
static void movie_load(uint8_t) __attribute__((noinline));
static void movie_step(void) __attribute__((noinline));
static void movie_fs_init(void);
extern volatile uint8_t sync_phase,sync_pulse;
'''
    for typ,names in [('static uint16_t','tm_maps,tm_fifo,tm_left,tm_head,tm_have,tm_size,tm_due,tm_start,tm_cache_left'),
        ('static uint8_t','tm_cache_at,tm_maps_bank,tm_fifo_bank,tm_state,tm_front,tm_next_ready,tm_batch'),('volatile uint8_t','po_movie_late')]:
        decl+=typ+' '+','.join(n+' UI_STORAGE' for n in names.split(','))+';\n'
    player=(ROOT/'src/TripletMoviePlayer.inc').read_text();helpers=player[player.index('static void tm_fail'):player.index('int main(void)')]
    helpers=helpers.replace('++tmi_sd_deferrals;','').replace('++tmi_sd_reads;','')
    helpers=helpers.replace('static void tm_fail(uint8_t code){tmi_error=code;fail(code);}','#define tm_fail fail')
    helpers=helpers.replace('if(!tm_left)tmi_stream_end_age=GetVsyncCounter()-tm_start;','')
    helpers=helpers.replace('tmi_ready_low[tmi_commit_count]=GetVsyncCounter()-tm_start;','').replace('tm_sd_epoch=po_epoch;','')
    begin=helpers.index('static void tm_read(');end=helpers.index('static void tm_cache(',begin)
    helpers=helpers[:begin]+'''#define tm_read CrowdRead
extern void tm_write(uint8_t,uint16_t,const void *,uint16_t) __asm__("MovieWriteEpoch");
'''+helpers[end:]
    helpers=helpers.replace('tm_read(tm_fifo+tm_head,','tm_read(tm_fifo_bank,tm_fifo+tm_head,').replace('tm_read(tm_fifo,','tm_read(tm_fifo_bank,tm_fifo,')
    helpers=helpers.replace('tm_read(tm_maps+(uint16_t)tm_front*384,','tm_read(tm_maps_bank,tm_maps+(uint16_t)tm_front*384,')
    helpers=helpers.replace('tm_read(tm_maps+(uint16_t)(tm_front&1)*384,','tm_read(tm_maps_bank,tm_maps+(uint16_t)(tm_front&1)*384,')
    helpers=helpers.replace('tm_read(tm_maps,','tm_read(tm_maps_bank,tm_maps,')
    # A consumed cache offset of 256 can wrap to zero: the next positive
    # request first refills the exhausted cache. Every token is <=80 bytes.
    helpers=helpers.replace('static void tm_consume(uint16_t n)','static void tm_consume(uint8_t n)')
    begin=helpers.index('    uint16_t n=tm_left<512?');end=helpers.index('    __asm__ __volatile__(".global tmi_sd_done',begin)
    helpers=helpers[:begin]+'''    uint16_t tail=(tm_head+tm_have)&(tm_size-1);
    tm_cache_left=0;tm_write(tm_fifo_bank,tm_fifo+tail,sector,512);
    if(epoch!=po_epoch)tm_fail(41);
    tm_have+=512;--tm_left;tm_next_ready=0;
'''+helpers[end:]
    begin=helpers.index('static void tm_decode(void){');helpers=helpers[:begin]+'#include "TripletMovieDecode.inc"\n'
    at=code.index('static void show_scene(uint8_t index){')
    code=code[:at]+decl+helpers+code[at:]
    at=code.index('static uint8_t buttons(uint16_t joy){')
    code=code[:at]+'#include "TripletMovieUi.inc"\n'+code[at:]
    code='#define FS_Read_Sector FS_Read_Sector_Fast\n#define FS_Next_Sector FS_Next_Sector_Fast\n'+code
    return code


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=OUT)
    p.add_argument('--cflag',action='append',default=[]);p.add_argument('--pair-mac',action='store_true')
    p.add_argument('--mac-source',type=Path,default=ROOT/'build/triplet-mac-pairs')
    p.add_argument('--freeze-timing',action='store_true');p.add_argument('--relax',action='store_true')
    p.add_argument('--outline-movie',action='append',default=[])
    p.add_argument('--wide-movie-batch',type=int,choices=(32,64,128),default=32)
    p.add_argument('--fast-decode',action='store_true')
    p.add_argument('--single-map',action='store_true')
    p.add_argument('--mixed-maps',action='store_true')
    p.add_argument('--recompile-core',action='store_true');p.add_argument('--core-cflag',action='append',default=[])
    args=p.parse_args();out=args.out.resolve();out.mkdir(exist_ok=True)
    (out/'budget.json').write_text(json.dumps(dict(passed=False,status='building'))+'\n')
    code=transform()
    assert not (args.single_map and args.mixed_maps)
    if args.mixed_maps:code='#define TMI_FLEX_MAP 1\n'+code
    if args.single_map:
        code='#define TMI_SINGLE_MAP 1\n'+code
        code=code.replace('tm_state UI_STORAGE,tm_front UI_STORAGE,','tm_state UI_STORAGE,')
    if args.fast_decode:
        decoder=(ROOT/'src/TripletMovieDecode.inc').read_text().replace('static void tm_decode(',
            'static void __attribute__((optimize("tree-dominator-opts","tree-loop-optimize","split-wide-types","move-loop-invariants"))) tm_decode(')
        code=code.replace('#include "TripletMovieDecode.inc"',decoder)
    if args.wide_movie_batch!=32:
        ui=(ROOT/'src/TripletMovieUi.inc').read_text().replace('tm_batch=sector[35]?32:16;',f'tm_batch=sector[35]?{args.wide_movie_batch}:16;')
        code=code.replace('#include "TripletMovieUi.inc"',ui)
    if args.outline_movie:
        for name in ('TripletMovieUi.inc','TripletMovieFightLoad.inc'):
            code=code.replace('#include "'+name+'"',(ROOT/'src'/name).read_text())
    for name in args.outline_movie:
        if name=='tm_decode':code=code.replace('#include "TripletMovieDecode.inc"',(ROOT/'src/TripletMovieDecode.inc').read_text())
        code=code.replace('static void '+name+'(','static void __attribute__((noinline)) '+name+'(')
    (out/'Playable.c').write_text(code);(out/'TripletCrowd.inc').write_bytes((BASE/'TripletCrowd.inc').read_bytes())
    (out/'scratch.ld').write_bytes((BASE/'scratch.ld').read_bytes());mode=out/'PlayableMode';mode.mkdir(exist_ok=True)
    for name in ('videoMode.h','videoMode.def.h','packed_pixels.inc','mac_rows.inc'):(mode/name).write_bytes((BASE/'PlayableMode'/name).read_bytes())
    if args.pair_mac:
        pair=args.mac_source.resolve();check=json.loads((pair/'validation.json').read_text())
        assert check['rows']==1133 and check['row_cycles']==77 and check['pixels_exact']
        (mode/'mac_rows.inc').write_bytes((pair/'mac_rows.inc').read_bytes())
    video=(BASE/'PlayableMode/videoMode.s').read_text()
    dispatch=' lds r20,po_scene\n tst r20\n breq .Lfight_active\n jmp .Lscene'
    assert dispatch in video
    video=video.replace(dispatch,' lds r20,po_scene\n tst r20\n breq .Lfight_active\n lds r20,po_buffered\n cpi r20,3\n brne .Lordinary_scene\n jmp .Lmovie\n.Lordinary_scene:\n jmp .Lscene',1)
    video=video.replace('.Lscene:\n WAIT r19,1240','.Lscene:\n WAIT r19,1235',1)
    probe.RELEASE=SOURCE
    movie=movie_raster().split('.Lprobe_ready:\n',1)[1].split('.Lend:\n',1)[0]
    movie=movie.replace('WAIT r19,1239','WAIT r19,1228',1).replace('crop_mode','po_buffered')
    movie=movie.replace('.Lscene_', '.Lmovie_raw_')
    begin=movie.index(' lds r20,po_buffered');end=movie.index('.Lcropped_row:',begin)
    movie=movie[:begin]+movie[end:]
    movie=movie.replace('WAIT r19,1228','WAIT r19,1234',1)
    video+='\n.Lmovie:\n'+movie;(mode/'videoMode.s').write_text(video)
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text());assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=out,K=ROOT/'kernel',sys=sys))
    flags[-1]=str(SOURCE/'PlayableStorage.h');flags.insert(-2,'-I'+str(SOURCE));flags.insert(-2,'-I'+str(ROOT/'src'));flags.insert(1,'-fno-tree-switch-conversion')
    flags[1:1]=args.cflag
    gcc=tool('avr-gcc');subprocess.run([gcc,*flags,'-c',str(out/'Playable.c'),'-o',str(out/'Playable.o')],check=True)
    subprocess.run([gcc,*flags[:-2],'-x','assembler-with-cpp','-c',str(ROOT/'kernel/uzeboxVideoEngineCore.s'),'-o',str(out/'uzeboxVideoEngineCore.o')],check=True)
    objects=[Path(v) for v in re.findall(r'^LOAD ([^\n]+\.o)$',(BASE/'Playable.map').read_text(),re.M) if Path(v).is_file() and Path(v).is_relative_to(ROOT)]
    objects=[out/v.name if v.name in ('Playable.o','uzeboxVideoEngineCore.o') else v for v in objects]
    if args.recompile_core:
        rebuilt=[]
        for obj in objects:
            if obj.name.startswith('PunchOut'):
                source=SOURCE/obj.with_suffix('.c').name;assert source.exists(),source
                target=out/obj.name;core_flags=flags.copy();core_flags[1:1]=args.core_cflag
                subprocess.run([gcc,*core_flags,'-c',str(source),'-o',str(target)],check=True);obj=target
            rebuilt.append(obj)
        objects=rebuilt
    for unit in (ROOT/'src/TripletMovieSd.c',ROOT/'src/TripletMovieSdCalls.s',ROOT/'src/TripletMovieTransfers.s',ROOT/'src/TrainingRow.s',SOURCE/'PlayableAudio.c'):
        obj=out/unit.with_suffix('.o').name;options=flags if unit.suffix=='.c' else [*flags[:-2],'-x','assembler-with-cpp']
        if unit.name=='PlayableAudio.c':options=[*flags,'-DPO_AUDIO_DIAGNOSTICS=0']
        subprocess.run([gcc,*options,'-c',str(unit),'-o',str(obj)],check=True)
        if any(p.name==obj.name for p in objects):objects=[obj if p.name==obj.name else p for p in objects]
        else:objects.append(obj)
    frozen={}
    if args.freeze_timing:
        from freeze_avr_timing import freeze
        locked=out/'timed';locked.mkdir(exist_ok=True)
        for i,obj in enumerate(objects):
            if obj.name=='TrainingRow.o':continue # Foreground scene decoder, no cycle-counted loops.
            target=locked/(str(i)+'-'+obj.name);frozen[obj.name]=freeze(obj,target);objects[i]=target
    assert not args.relax or args.freeze_timing,'Protect timed assembly before enabling relaxation'
    subprocess.run([gcc,*flags,*(['-Wl,--relax'] if args.relax else []),'-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),'-Wl,-T,'+str(out/'scratch.ld'),
        '-Wl,-Tdata=0x800590,--gc-sections,-Map='+str(out/'Playable.map'),*map(str,objects),'-o',str(out/'Playable.elf')],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(out/'Playable.elf'),str(out/'Playable.bin')],check=True)
    _,symbols=load(out/'Playable.elf');size=(out/'Playable.bin').stat().st_size
    shared_sources=[Path(__file__),BASE/'Playable.c',BASE/'TripletCrowd.inc',SOURCE/'PlayableStorage.h',
        *sorted((ROOT/'src').glob('TripletMovie*')),
        *(ROOT/'src'/n for n in ('TripletAssets.h','TripletPrepare.inc','TripletCrowdSeeds.inc','TripletCrowdSlots.inc','TrainingRow.s'))]
    if args.recompile_core:shared_sources+=sorted(SOURCE.glob('PunchOut*.c'))+sorted(SOURCE.glob('PunchOut*.h'))
    (out/'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'),'-n','-S',str(out/'Playable.elf')],text=True))
    report=dict(linked=True,runtime_verified=False,packaged=False,complete_game=False,compiled_entry_fixture=False,
        flash=size,flash_budget=61440,flash_fits=size<=61440,flash_over=max(0,size-61440),
        additional_cflags=args.cflag,
        core_recompiled=args.recompile_core,core_cflags=args.core_cflag,
        outlined_movie=args.outline_movie,
        wide_movie_batch=args.wide_movie_batch,
        fast_decode=args.fast_decode,
        single_row_map=args.single_map,
        mixed_row_maps=args.mixed_maps,
        shared_source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in shared_sources if p.is_file()},
        generated_source_sha256={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in
            ('Playable.c','TripletCrowd.inc','PlayableMode/videoMode.s','PlayableMode/mac_rows.inc','scratch.ld')},
        paired_mac_rows=args.pair_mac,
        relaxed=args.relax,frozen_timing=frozen,
        ui_bytes=symbols['__triplet_ui_end']-symbols['__triplet_ui_start'],heap_start=symbols['__heap_start']&65535,
        elf_sha256=hashlib.sha256((out/'Playable.elf').read_bytes()).hexdigest())
    (out/'budget.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
