"""Build a complete-bout diagnostic with the native core/audio/HUD updates."""
import argparse,ast,hashlib,json,re,subprocess,sys,tempfile
from pathlib import Path
from avr_tools import tool
from mac_row_compiler import trim_delay_ladders
from triplet_video import video_source,mixer_source

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'default/training-runtime'
OUT=ROOT/'build/triplet-bout-hardware'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inline-reader',action='store_true')
    parser.add_argument('--fold-crowd',action='store_true')
    parser.add_argument('--associative-crowd',action='store_true')
    parser.add_argument('--static-crowd',action='store_true')
    args=parser.parse_args()
    if args.static_crowd:args.associative_crowd=True
    if args.inline_reader:OUT=ROOT/'build/triplet-bout-inline'
    if args.fold_crowd:OUT=ROOT/'build/triplet-bout-fold'
    if args.associative_crowd:OUT=ROOT/'build/triplet-bout-associative'
    if args.static_crowd:OUT=ROOT/'build/triplet-bout-static'
    mode=OUT/'PlayableMode';mode.mkdir(parents=True,exist_ok=True)
    if args.fold_crowd:
        crowd=(ROOT/'src/TripletCrowd.inc').read_text()
        old='((uint8_t)(po_pose*7)^(uint8_t)po_x^((uint8_t)top*3))'
        assert crowd.count(old)==1
        (OUT/'TripletCrowd.inc').write_text(crowd.replace(old,'((uint8_t)(po_pose*7)^(po_pose>>3)^(uint8_t)po_x^((uint8_t)top*3))'))
    if args.associative_crowd:
        assert not args.fold_crowd
        crowd=(ROOT/'src/TripletCrowd.inc').read_text()
        crowd=crowd.replace('static uint16_t crowd_prepare(uint8_t *pending_profile){',
            '#include "TripletCrowdSlots.inc"\nstatic uint16_t crowd_prepare(uint8_t *pending_profile){')
        crowd=crowd.replace('CW_OUT[5]=profile;', 'CW_OUT[5]=profile;CW_OUT[6]=(uint8_t)po_ticks;CW_OUT[7]=0;')
        crowd=crowd.replace('front=CW->front;\n        else{','{front=CW->front;if(CW->base>>8)crowd_stamp(PO_TripletCrowdSlot((CW->base>>8)-1));}\n        else{')
        begin=crowd.index('            uint16_t slot=PO_TripletCrowdSlot(')
        end=crowd.index('                ++CW->hits;',begin)
        crowd=crowd[:begin]+'''            uint32_t found=crowd_slot(top);uint16_t slot=found;uint8_t hit=found>>31;
            if(hit){
'''+crowd[end:]
        crowd=crowd.replace('front=crowd_present(slot);','front=crowd_present(slot);crowd_stamp(slot);')
        crowd=crowd.replace('front=crowd_build(slot,profile,top);','front=crowd_build(slot,profile,top);crowd_stamp(slot);')
        if args.static_crowd:
            crowd='#define PO_T3_STATIC_CROWD 1\n'+crowd
            crowd=crowd.replace('#include "TripletCrowdSlots.inc"','#include "TripletCrowdSeeds.inc"\n#include "TripletCrowdSlots.inc"')
            crowd=crowd.replace('crowd_finish(uint16_t back,uint16_t slot)', 'crowd_finish(uint16_t back,uint16_t slot,uint8_t bank)')
            crowd=crowd.replace('crowd_present(uint16_t slot)', 'crowd_present(uint16_t slot,uint8_t bank)')
            crowd=crowd.replace('crowd_read(0,slot+8,','crowd_read(bank,slot+8,')
            crowd=crowd.replace('crowd_read(0,data,CW_BG,count)','crowd_read(bank,data,CW_BG,count)')
            crowd=crowd.replace('crowd_finish(back,slot)','crowd_finish(back,slot,bank)')
            crowd=crowd.replace('front=crowd_present(slot);crowd_stamp(slot);',
                'front=crowd_present(slot,(found>>16)&1);if(found&0x40000000UL)CW->base=(uint8_t)CW->base;else crowd_stamp(slot);')
        (OUT/'TripletCrowd.inc').write_text(crowd)
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text())
    assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=OUT,K=ROOT/'kernel',sys=sys))
    flags[-1]=str(SOURCE/'PlayableStorage.h');flags.insert(-2,'-I'+str(SOURCE));flags.insert(-2,'-I'+str(ROOT/'src'))
    flags.insert(1,'-fno-tree-switch-conversion')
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
extern volatile uint8_t po_driver_request,po_driver_ready,po_driver_input,po_driver_max_gap,po_driver_stall_count,po_driver_last_epoch;
extern volatile uint16_t po_driver_limit;
int main(void){
    po_driver_request=po_driver_input=po_driver_max_gap=po_driver_stall_count=po_driver_last_epoch=0;po_driver_limit=po_missed=0;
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
            po_mac=po_mac_x=po_mac_y=po_mac_color=0;po_ticks=po_missed=0;po_driver_max_gap=0;
            crowd_load();crowd_init();crowd_cache_reset();
            crowd_start_match();crowd_read(0,32789,core.ram+0x42,2);PO_TableReset();
            PO_AudioInit(24576);memset(ring_last,255,25);
        }
        else if(po_driver_request==4){PO_GameplayRam_SetMacStars(core.ram,PO_RAM_SIZE,3);} /* Test fixture only. */
        else{
            if(po_driver_request==3 || po_driver_request==5){
                PO_AudioService();
                uint8_t action=core.mac_action,phase=core.round_flow.phase,count=core.round_flow.count;
                PO_SetInput(&core,po_driver_request==5?buttons(ReadJoypad(0)):po_driver_input);PO_Frame(&core,0);++po_ticks;
                if(core.sound_id)PO_AudioEffect(0,core.sound_id==0x48?3:19);
                if(core.mac_action!=action){
                    if(core.mac_action==PO_MAC_DODGE_LEFT || core.mac_action==PO_MAC_DODGE_RIGHT)PO_AudioEffect(0,17);
                    if(core.mac_action==PO_MAC_STAR_PUNCH)PO_AudioEffect(0,22);
                }
                if(core.round_flow.phase!=phase && (core.round_flow.phase==1 || core.round_flow.phase==2)){
                    PO_AudioEffect(0,2);PO_AudioEffect(1,2);
                }
                if(core.round_flow.count!=count && (core.round_flow.phase==1 || core.round_flow.phase==2))PO_AudioEffect(0,16);
                for(uint8_t ch=0;ch<2;++ch){PO_AudioEffect(ch,PO_RamRead8(&core,0xF0+ch));PO_RamWrite8(&core,0xF0+ch,0);}
                po_down=core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;
                uint8_t track=0;
                uint16_t victory_age=((uint16_t)core.round_flow.timer<<8)|core.round_flow.hold_frames;
                po_audio_crowd=(core.round_flow.phase==1 && core.round_flow.hold_frames>=56) || (core.round_flow.phase==5 && victory_age<460);
                if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_VICTORY)track=1;
                else if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT)track=2;
                else if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT)track=1;
                PO_AudioTrack(track);PO_AudioService();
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
        if(po_driver_request==5){
            uint8_t epoch=po_epoch,fields=epoch-po_driver_last_epoch;
            po_driver_last_epoch=epoch;
            if(fields>1){
                po_missed+=fields-1;
                if(po_driver_stall_count<19){
                    CW_OUT[0]=po_ticks;CW_OUT[1]=po_ticks>>8;CW_OUT[2]=fields;
                    CW_OUT[3]=po_pose;CW_OUT[4]=po_mac;CW_OUT[5]=core.round_flow.phase;
                    crowd_write(0,(uint16_t)PO_T3_EXTRA+394+(uint16_t)po_driver_stall_count*6,CW_OUT,6);
                    ++po_driver_stall_count;
                }
            }
            if(fields>po_driver_max_gap)po_driver_max_gap=fields;
            if(po_ticks<po_driver_limit && core.round_flow.phase!=PO_ROUND_FLOW_PHASE_FIGHT_OVER)continue;
        }
        po_driver_request=0;
        __asm__ __volatile__(".global po_driver_idle\\npo_driver_idle:":::"memory");
    }
}
'''
    # Explicit scratch sections keep the raster ABI stable as unused UI code
    # is removed from this focused diagnostic. The stack starts after both.
    source=source.replace('uint8_t po_lines[448],po_enabled,po_blue;',
        'uint8_t po_lines[448] __attribute__((section(".triplet_lines")));uint8_t po_enabled,po_blue;')
    source=source.replace('} po_storage;','} po_storage __attribute__((section(".triplet_storage")));')
    source=source.replace('volatile uint16_t po_missed;','extern volatile uint16_t po_missed;')
    if args.static_crowd:source=source.replace('if(po_driver_stall_count<19){','if(0){')
    (OUT/'Playable.c').write_text(source)
    (OUT/'scratch.ld').write_text('''SECTIONS {
 po_driver_request = ABSOLUTE(0x800586);
 po_driver_ready = ABSOLUTE(0x800587);
 po_driver_input = ABSOLUTE(0x800588);
 po_driver_max_gap = ABSOLUTE(0x800589);
 po_driver_limit = ABSOLUTE(0x80058a);
 po_missed = ABSOLUTE(0x80058c);
 po_driver_stall_count = ABSOLUTE(0x80058e);
 po_driver_last_epoch = ABSOLUTE(0x80058f);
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
    # These shipping LTO units already contain generated SRAM switch tables.
    # Recompile their unchanged sources so the diagnostic's branch option
    # also applies before GIMPLE serialization.
    for name in ('PunchOutCore','PunchOutTables','PunchOutControlVM','PunchOutContactVM','PunchOutFightProfile','PunchOutOpponents'):
        obj=OUT/(name+'.o');local[obj.name]=obj
        subprocess.run([tool('avr-gcc'),*flags,'-c',str(SOURCE/(name+'.c')),'-o',str(obj)],check=True)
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
        fold_crowd=args.fold_crowd,
        associative_crowd=args.associative_crowd,
        static_crowd=args.static_crowd,
        capacity=131072,single_padded_uze=True,packrom_dependency=True,
        elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'src/TripletCrowd.inc',ROOT/'src/TripletCrowdRow.s',ROOT/'src/TripletCrowdEncode.s',
             ROOT/'src/TripletPrepare.inc',ROOT/'src/TripletPose.c',ROOT/'src/TripletPublish.c')})
    report['generated_source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (OUT/'Playable.c',OUT/'scratch.ld',mode/'videoMode.s',OUT/'2a03_inline.s')}
    for p in (OUT/'TripletCrowd.inc',OUT/'TripletPose.c'):
        if p.exists():report['generated_source_sha256'][str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    if args.associative_crowd:report['source_sha256']['src/TripletCrowdSlots.inc']=hashlib.sha256((ROOT/'src/TripletCrowdSlots.inc').read_bytes()).hexdigest()
    if args.static_crowd:report['source_sha256']['src/TripletCrowdSeeds.inc']=hashlib.sha256((ROOT/'src/TripletCrowdSeeds.inc').read_bytes()).hexdigest()
    (OUT/'build.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
