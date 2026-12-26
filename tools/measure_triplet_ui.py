"""Link the original scene/main flow to measure its real T3 flash/RAM budget.

This is not packaged: intro residency and timing remain unimplemented.
"""
import argparse,ast,hashlib,json,re,subprocess,sys
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'default/training-runtime'
BASE=ROOT/'build/triplet-bout-static';OUT=ROOT/'build/triplet-ui-budget'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--cflag',action='append',default=[])
    parser.add_argument('--compact-mac',action='store_true')
    args=parser.parse_args();OUT=args.out.resolve()
    OUT.mkdir(parents=True,exist_ok=True);source=(SOURCE/'Playable.c').read_text()
    begin=source.index('/* Live crowd strip.');end=source.index('/* Screen resources',begin)
    source=source[:begin]+'#include "TripletCrowd.inc"\n#include "TripletPrepare.inc"\n'+source[end:]
    begin=source.index('static void load_opponent(void){');end=source.index('static uint8_t buttons(',begin)
    source=source[:begin]+'#include "TripletFightLoad.inc"\n'+source[end:]
    source=source.replace('if(memcmp(sector,"PFB1",4))','if(dword(sector)!=0x31424650UL)')
    source=source.replace('if(memcmp(sector,"PSC2",4))','if(dword(sector)!=0x32435350UL)')
    source=source.replace('if(po_spi_banks<4)fail(2);','if(po_spi_banks<2)fail(2);')
    source=source.replace('po_spi_banks=SpiRamInitGetSize();','PORTD|=_BV(PD6);po_spi_banks=SpiRamInitGetSize();')
    source=source.replace('    WaitVsync(1);show_scene(81);',
        '    __asm__ __volatile__(".global po_ui_started\\npo_ui_started:":::"memory");\n    WaitVsync(1);show_scene(81);')
    source=source.replace('compact?192:(uint8_t)(po_scene-22)<2?1:232);',
        'compact?192:(uint8_t)(po_scene-22)<2?1:232);\n    __asm__ __volatile__(".global po_ui_scene_loaded\\npo_ui_scene_loaded:":::"memory");')
    # This target always uses exactly two banks. The old four-bank entrance
    # preloader consumes legacy fight images and is unreachable on 128 KiB.
    source=source.replace('po_spi_banks>=4','0')
    begin=source.index('    if((uint8_t)(index-82)<14 && po_scene_bank){')
    end=source.index('    if(index==14)',begin)
    source=source[:begin]+source[end:]
    source=source.replace('if(resident_intro() && !po_fast_ready)inflate_fight();','/* Raw fight resources replace this legacy expansion. */')
    source=source.replace('fade_span(po_palette,po_scene?768:256,limit);','fade_span(po_palette,768,limit);')
    source=source.replace('uint16_t old=0,last=0;','uint16_t old=0,last=0;\n extern uint8_t __triplet_ui_start,__triplet_ui_end;\n memset(&__triplet_ui_start,0,(uint16_t)&__triplet_ui_end-(uint16_t)&__triplet_ui_start);')
    source=source.replace('if(po_page==1 && elapsed>1)', 'if(po_page==1)ClearVsyncFlag();\n        if(po_page==1 && elapsed>1)')
    # First-stage RAW1 round movies include a second PSC2 resource. Only
    # load their first stage into RAM; the native next=8 path opens stage two.
    source=source.replace('uint32_t bytes=dword(sector+4);\n    if(bytes<19968',
        'uint32_t bytes=dword(sector+4);if(sector[10]==8 && word(sector+288))bytes=(uint32_t)word(sector+288)*512;\n    if(bytes<19968')
    source=source.replace('uint8_t po_lines[448],po_enabled,po_blue;',
        'uint8_t po_lines[448] __attribute__((section(".triplet_lines")));uint8_t po_enabled,po_blue;')
    source=source.replace('} po_storage;','} po_storage __attribute__((section(".triplet_storage")));')
    source=source.replace('volatile uint16_t po_missed;','extern volatile uint16_t po_missed;')
    source=source.replace('volatile uint16_t po_ticks,po_age,po_sd_reads;',
        'volatile uint16_t po_ticks;volatile uint16_t po_age UI_STORAGE;extern volatile uint16_t po_sd_reads;')
    source=source.replace('volatile uint8_t po_page,po_action,po_opp_action,po_phase,po_health,po_opp_health;',
        'volatile uint8_t po_page UI_STORAGE;volatile uint8_t po_action,po_opp_action,po_phase,po_health,po_opp_health;')
    source=source.replace('volatile uint8_t po_pose,po_mac,po_error,po_opponent,po_loading;',
        'volatile uint8_t po_pose,po_mac,po_error,po_opponent;volatile uint8_t po_loading UI_STORAGE;')
    source=source.replace('static sdc_struct_t fs;', 'static sdc_struct_t fs UI_STORAGE;')
    groups=[('volatile uint8_t','po_pause'),('static uint8_t','po_buffered'),
        ('static uint8_t','po_spi_banks,po_fast_ready'),('static uint8_t','po_scrolling,po_transition_clock'),
        ('static uint8_t','po_buffer_ready'),('static uint8_t','po_resume,po_next,po_losses,po_duration,po_wins,po_kos'),
        ('__uint24','po_anim'),('static uint16_t','po_anim_due'),('uint16_t','po_anim_start'),('uint8_t','po_anim_index,po_anim_ahead')]
    for typ,names in groups:
        old=typ+' '+names+';';new=typ+' '+','.join(name+' UI_STORAGE' for name in names.split(','))+';'
        assert old in source,old;source=source.replace(old,new)
    source='#define UI_STORAGE __attribute__((section(".triplet_ui")))\n'+source
    (OUT/'Playable.c').write_text(source);(OUT/'TripletCrowd.inc').write_bytes((BASE/'TripletCrowd.inc').read_bytes())
    script=(BASE/'scratch.ld').read_text().replace(' po_driver_limit = ABSOLUTE(0x80058a);',
        ' po_driver_limit = ABSOLUTE(0x80058a);\n po_sd_reads = ABSOLUTE(0x80058a);')
    script=script.replace(' __heap_start = .;',
        ' .triplet_ui (NOLOAD) : { __triplet_ui_start = .; *(.triplet_ui) __triplet_ui_end = .; }\n __heap_start = .;')
    (OUT/'scratch.ld').write_text(script)
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text())
    assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=OUT,K=ROOT/'kernel',sys=sys))
    flags[-1]=str(SOURCE/'PlayableStorage.h');flags.insert(-2,'-I'+str(SOURCE));flags.insert(-2,'-I'+str(ROOT/'src'))
    flags.insert(1,'-fno-tree-switch-conversion')
    flags[1:1]=args.cflag
    subprocess.run([tool('avr-gcc'),*flags,'-c',str(OUT/'Playable.c'),'-o',str(OUT/'Playable.o')],check=True)
    paths=re.findall(r'^LOAD ([^\n]+\.o)$',(BASE/'Playable.map').read_text(),re.M)
    objects=[Path(p) for p in paths if Path(p).is_file() and Path(p).parent in (SOURCE,BASE)]
    objects=[OUT/'Playable.o' if p.name=='Playable.o' else p for p in objects]
    mac=None
    if args.compact_mac:
        from compact_triplet_mac import compact
        mode=OUT/'PlayableMode';mode.mkdir(exist_ok=True)
        for name in ('videoMode.s','videoMode.h','videoMode.def.h','packed_pixels.inc'):
            (mode/name).write_bytes((BASE/'PlayableMode'/name).read_bytes())
        rows,mac=compact((SOURCE/'PlayableMode/mac_rows.inc').read_text().splitlines())
        (mode/'mac_rows.inc').write_text('\n'.join(rows)+'\n')
        obj=OUT/'uzeboxVideoEngineCore.o'
        subprocess.run([tool('avr-gcc'),*flags[:-2],'-x','assembler-with-cpp','-c',str(ROOT/'kernel/uzeboxVideoEngineCore.s'),'-o',str(obj)],check=True)
        assert sum(p.name==obj.name for p in objects)==1
        objects=[obj if p.name==obj.name else p for p in objects]
    subprocess.run([tool('avr-gcc'),*flags,'-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),
        '-Wl,-T,'+str(OUT/'scratch.ld'),'-Wl,-Tdata=0x800590,--gc-sections,-Map='+str(OUT/'Playable.map'),
        *map(str,objects),'-o',str(OUT/'Playable.elf')],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(OUT/'Playable.elf'),str(OUT/'Playable.bin')],check=True)
    _,symbols=load(OUT/'Playable.elf');size=(OUT/'Playable.bin').stat().st_size
    report=dict(linked=True,runtime_verified=False,packaged=False,flash=size,flash_budget=61440,
        flash_fits=size<=61440,flash_over=max(0,size-61440),bss_end=symbols['__bss_end']&65535,
        ui_bytes=symbols['__triplet_ui_end']-symbols['__triplet_ui_start'],heap_start=symbols['__heap_start']&65535,
        field_469_handoff_verified=False,elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest())
    report['additional_cflags']=args.cflag
    report['mac_compaction']=mac
    (OUT/'budget.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
