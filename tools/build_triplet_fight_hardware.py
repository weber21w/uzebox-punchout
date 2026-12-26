"""Build a paired fight-preparation/core diagnostic, not a playable release."""
import argparse,ast,hashlib,json,re,subprocess,sys,tempfile
from pathlib import Path
from avr_tools import tool
from mac_row_compiler import trim_delay_ladders
from triplet_video import video_source,mixer_source

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'default/training-runtime'
OUT=ROOT/'build/triplet-fight-hardware'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inline-reader',action='store_true')
    args=parser.parse_args()
    if args.inline_reader:OUT=ROOT/'build/triplet-fight-inline'
    mode=OUT/'PlayableMode';mode.mkdir(parents=True,exist_ok=True)
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text())
    assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=OUT,K=ROOT/'kernel',sys=sys))
    flags[-1]=str(SOURCE/'PlayableStorage.h');flags.insert(-2,'-I'+str(SOURCE));flags.insert(-2,'-I'+str(ROOT/'src'))
    for name in ('videoMode.h','videoMode.def.h','mac_rows.inc','packed_pixels.inc'):
        (mode/name).write_bytes((SOURCE/'PlayableMode'/name).read_bytes())
    video,packed,plan=video_source((SOURCE/'PlayableMode/videoMode.s').read_text())
    (mode/'videoMode.s').write_text(video);(mode/'packed_pixels.inc').write_text(packed)
    rows,trim=trim_delay_ladders((mode/'mac_rows.inc').read_text().splitlines())
    (mode/'mac_rows.inc').write_text('\n'.join(rows)+'\n')
    (OUT/'2a03_inline.s').write_text(mixer_source((SOURCE/'2a03_inline.s').read_text()))
    source=(SOURCE/'Playable.c').read_text()
    begin=source.index('/* Live crowd strip.');end=source.index('/* Screen resources',begin)
    source=source[:begin]+'#include "TripletCrowd.inc"\n#include "TripletPrepare.inc"\n'+source[end:]
    source=source[:source.index('int main(void){')]+'''
volatile uint8_t po_driver_request,po_driver_ready,po_driver_input;
int main(void){
    mark_stack();
    po_spi_banks=SpiRamInitGetSize();SetRenderingParameters(16,0);po_enabled=0;
    SetUserPostVsyncCallback(PO_AudioVsync);
    po_driver_ready=1;
    for(;;){
        if(!po_driver_request)continue;
        __asm__ __volatile__(".global po_driver_begin\\npo_driver_begin:":::"memory");
        ClearVsyncFlag();
        if(po_driver_request==2){
            crowd_read(0,32768,po_lines,64);poses=word(po_lines+10);height=po_lines[12];ymin=po_lines[13];ybase=po_lines[14];
            xmin=po_lines[16];xmax=po_lines[17];dummy=dword(po_lines+24);descriptor_base=dword(po_lines+32);
            cached_pose=255;po_command_front=(uint16_t)PO_T3_COMMAND_FRONT;
            po_mac=po_mac_x=po_mac_y=po_mac_color=0;po_ticks=0;
            crowd_load();crowd_init();crowd_cache_reset();
            crowd_start_match();crowd_read(0,32789,core.ram+0x42,2);PO_TableReset();
            PO_AudioInit(24576);memset(ring_last,255,25);
        }
        else if(po_driver_request==4){PO_GameplayRam_SetMacStars(core.ram,PO_RAM_SIZE,3);} /* Test fixture only. */
        else{
            if(po_driver_request==3){
                PO_SetInput(&core,po_driver_input);PO_Frame(&core,0);++po_ticks;
                __asm__ __volatile__(".global po_driver_core_done\\npo_driver_core_done:":::"memory");
                position();
                __asm__ __volatile__(".global po_driver_position_done\\npo_driver_position_done:":::"memory");
                hud();
                __asm__ __volatile__(".global po_driver_hud_done\\npo_driver_hud_done:":::"memory");
                po_action=core.mac_action;po_phase=core.round_flow.phase;
                po_health=core.mac_stamina;po_opp_health=core.opponent_stamina;
            }
            prepare();
        }
        __asm__ __volatile__(".global po_driver_done\\npo_driver_done:":::"memory");
        po_driver_request=0;
    }
}
'''
    # Explicit scratch sections keep the raster ABI stable as unused UI code
    # is removed from this focused diagnostic. The stack starts after both.
    source=source.replace('uint8_t po_lines[448],po_enabled,po_blue;',
        'uint8_t po_lines[448] __attribute__((section(".triplet_lines")));uint8_t po_enabled,po_blue;')
    source=source.replace('} po_storage;','} po_storage __attribute__((section(".triplet_storage")));')
    (OUT/'Playable.c').write_text(source)
    (OUT/'scratch.ld').write_text('''SECTIONS {
 .triplet_storage 0x800b38 (NOLOAD) : { *(.triplet_storage) }
 .triplet_lines 0x800da5 (NOLOAD) : { *(.triplet_lines) }
 .noinit 0x800f65 (NOLOAD) : { *(.noinit*) }
 __heap_start = .;
 ASSERT((ADDR(.bss) & 65535) + SIZEOF(.bss) <= 0xb38, "Diagnostic globals overlap scratch")
} INSERT AFTER .bss;
''')
    objects=re.findall(r'^LOAD ([^\n]+\.o)$',(SOURCE/'Playable.map').read_text(),re.M)
    objects=[Path(p) for p in objects if Path(p).is_file() and Path(p).parent==SOURCE]
    local={}
    pose_source=ROOT/'src/TripletPose.c'
    if args.inline_reader:
        pose_source=OUT/'TripletPose.c'
        pose_source.write_text((ROOT/'src/TripletPose.c').read_text().replace('static uint8_t next_byte(void){',
            'static __attribute__((always_inline)) inline uint8_t next_byte(void){'))
    for name,path in [('Playable.c',OUT/'Playable.c'),('uzeboxVideoEngineCore.s',ROOT/'kernel/uzeboxVideoEngineCore.s'),
        ('uzeboxSoundEngineCore.s',ROOT/'kernel/uzeboxSoundEngineCore.s'),
        ('TripletCrowdRow.s',ROOT/'src/TripletCrowdRow.s'),('TripletCrowdEncode.s',ROOT/'src/TripletCrowdEncode.s'),
        ('TripletPose.c',pose_source),('TripletPublish.c',ROOT/'src/TripletPublish.c'),
        ('CompactCrowdBlend.s',ROOT/'src/CompactCrowdBlend.s')]:
        obj=OUT/Path(name).with_suffix('.o');local[obj.name]=obj
        lang=['-x','assembler-with-cpp'] if path.suffix=='.s' else []
        compile_flags=flags[:-2] if lang else flags
        subprocess.run([tool('avr-gcc'),*compile_flags,*lang,'-c',str(path),'-o',str(obj)],check=True)
    linked=[local.pop(p.name,p) for p in objects]+list(local.values())
    subprocess.run([tool('avr-gcc'),*flags,'-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),
        '-Wl,-T,'+str(OUT/'scratch.ld'),'-Wl,-Tdata=0x800590,--gc-sections,-Map='+str(OUT/'Playable.map'),
        *map(str,linked),'-o',str(OUT/'Playable.elf')],check=True)
    for fmt,suffix in (('binary','bin'),('ihex','hex')):
        subprocess.run([tool('avr-objcopy'),'-O',fmt,'-R','.eeprom',str(OUT/'Playable.elf'),str(OUT/('Playable.'+suffix))],check=True)
    (OUT/'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'),'-n','-S',str(OUT/'Playable.elf')],text=True))
    original=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    with tempfile.TemporaryDirectory(dir=OUT) as temporary:
        staging=Path(temporary);(staging/'assets.dat').write_bytes(original[61952:])
        (staging/'gameinfo.properties').write_text('name=PunchOut paired fight diagnostic\nyear=2026\nspiram=2\ndependency=assets.dat\n')
        subprocess.run([str(ROOT.parents[1]/'bin/packrom'),str(OUT/'Playable.hex'),'PUNCHOUT.UZE','gameinfo.properties'],cwd=staging,check=True,stdout=subprocess.DEVNULL)
        (staging/'PUNCHOUT.UZE').replace(OUT/'PUNCHOUT.UZE')
    report=dict(diagnostic_only=True,gameplay=False,flash=len((OUT/'Playable.bin').read_bytes()),
        inline_reader=args.inline_reader,
        capacity=131072,single_padded_uze=True,packrom_dependency=True,
        elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'src/TripletCrowd.inc',ROOT/'src/TripletCrowdRow.s',ROOT/'src/TripletCrowdEncode.s',
             ROOT/'src/TripletPrepare.inc',ROOT/'src/TripletPose.c',ROOT/'src/TripletPublish.c')})
    (OUT/'build.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
