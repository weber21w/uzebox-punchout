"""Link an entrance/fight bridge with a compiled Sandman entry fixture.

This is a development cartridge, not the original UI or full campaign.
All runtime bytes still come from one padded dependency= UZE.
"""
import argparse,ast,hashlib,json,re,struct,subprocess,sys,tempfile
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from compact_triplet_mac import compact
import probe_128k_round_scanout as probe
from triplet_movie_raster import source as movie_raster

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'default/training-runtime'
BASE=ROOT/'build/triplet-loader';OUT=ROOT/'build/triplet-movie-fight'


def entry_source(raw):
    encoded=bytearray();at=0
    while at<len(raw):
        begin=at
        while at<len(raw) and not raw[at] and at-begin<255:at+=1
        zeros=at-begin;begin=at
        while at<len(raw) and (raw[at] or (at+1<len(raw) and raw[at+1])) and at-begin<255:at+=1
        encoded+=bytes((zeros,at-begin))+raw[begin:at]
    return 'static const uint8_t bridge_entry[] PROGMEM={'+','.join(map(str,encoded))+'''};
static void bridge_restore_entry(void){
    memset(&core,0,sizeof core);
    for(uint16_t at=0,to=0;to<sizeof core;){
        to+=pgm_read_byte(bridge_entry+at++);uint8_t n=pgm_read_byte(bridge_entry+at++);
        memcpy_P((uint8_t*)&core+to,bridge_entry+at,n);at+=n;to+=n;
    }
}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=OUT)
    p.add_argument('--resource',type=Path,default=ROOT/'build/triplet-movies-native-margins/m11-r2.bin');args=p.parse_args()
    out=args.out.resolve();out.mkdir(exist_ok=True)
    (out/'build.json').write_text(json.dumps(dict(passed=False,status='building'))+'\n')
    text=(BASE/'Playable.c').read_text().split('#include "TripletLoader.inc"')[0]
    text=text.replace('#define fs (*(sdc_struct_t *)(po_lines))','#define fs (*(sdc_struct_t *)(po_lines+384))')
    text='#define FS_Read_Sector FS_Read_Sector_Fast\n#define FS_Next_Sector FS_Next_Sector_Fast\n'+text
    movie=(ROOT/'src/TripletMoviePlayer.inc').read_text();helpers=movie[movie.index('static void tm_fail'):movie.index('int main(void)')]
    helpers=helpers.replace('++tmi_sd_deferrals;','').replace('++tmi_sd_reads;','')
    helpers=helpers.replace('if(!tm_left)tmi_stream_end_age=GetVsyncCounter()-tm_start;','')
    helpers=helpers.replace('tmi_ready_low[tmi_commit_count]=GetVsyncCounter()-tm_start;','')
    helpers=helpers.replace('(uint8_t*)&po_storage+512','sector+256')
    declarations='#define TMI_STORAGE __attribute__((section(".triplet_ui")))\n'
    for typ,names in [('volatile uint8_t','tmi_error,tmi_done,tmi_late'),('volatile uint16_t','tmi_age'),
        ('static uint32_t','tm_maps,tm_fifo,tm_left'),('static uint16_t','tm_head,tm_have,tm_size,tm_due,tm_start,tm_cache_at,tm_cache_left'),
        ('static uint8_t','tm_state,tm_front,tm_next_ready,tm_sd_epoch')]:
        declarations+=typ+' '+','.join(n+' TMI_STORAGE' for n in names.split(','))+';\n'
    declarations+='extern volatile uint8_t sync_phase,sync_pulse;\n'
    before=(ROOT/'build/128k-current/sandman-bout-reference/pre-update.bin').read_bytes()
    text+=declarations+helpers+entry_source(before)+'#include "TripletMovieFight.inc"\n'
    (out/'Playable.c').write_text(text);(out/'TripletCrowd.inc').write_bytes((BASE/'TripletCrowd.inc').read_bytes())
    script=(BASE/'scratch.ld').read_text().replace(' __heap_start = .;',
        ' .triplet_ui (NOLOAD) : { __triplet_ui_start = .; *(.triplet_ui) __triplet_ui_end = .; }\n __heap_start = .;')
    (out/'scratch.ld').write_text(script)
    mode=out/'PlayableMode';mode.mkdir(exist_ok=True)
    for name in ('videoMode.h','videoMode.def.h','packed_pixels.inc'):
        (mode/name).write_bytes((ROOT/'build/triplet-bout-static/PlayableMode'/name).read_bytes())
    rows,mac=compact((SOURCE/'PlayableMode/mac_rows.inc').read_text().splitlines())
    (mode/'mac_rows.inc').write_text('\n'.join(rows)+'\n')
    probe.RELEASE=SOURCE
    movie_code=movie_raster().split('.Lprobe_ready:\n',1)[1].split('.Lend:\n',1)[0]
    movie_code=movie_code.replace('WAIT r19,1239','WAIT r19,1232',1)
    movie_code=movie_code.replace('crop_mode','po_scene')
    video=(ROOT/'build/triplet-bout-static/PlayableMode/videoMode.s').read_text().split('.Lscene:\n',1)[0]
    video=video.replace('.Lfight_active:\n','.Lfight_active:\n.global bridge_fight_scan\nbridge_fight_scan:\n',1)
    video+='.Lscene:\n'+movie_code
    (mode/'videoMode.s').write_text(video)
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text())
    assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=out,K=ROOT/'kernel',sys=sys))
    flags[-1]=str(SOURCE/'PlayableStorage.h');flags.insert(-2,'-I'+str(SOURCE));flags.insert(-2,'-I'+str(ROOT/'src'))
    flags.insert(1,'-fno-tree-switch-conversion')
    gcc=tool('avr-gcc')
    subprocess.run([gcc,*flags,'-c',str(out/'Playable.c'),'-o',str(out/'Playable.o')],check=True)
    subprocess.run([gcc,*flags[:-2],'-x','assembler-with-cpp','-c',str(ROOT/'kernel/uzeboxVideoEngineCore.s'),'-o',str(out/'uzeboxVideoEngineCore.o')],check=True)
    paths=re.findall(r'^LOAD ([^\n]+\.o)$',(BASE/'Playable.map').read_text(),re.M)
    objects=[Path(v) for v in paths if Path(v).is_file() and Path(v).parent in (SOURCE,BASE,ROOT/'build/triplet-bout-static')]
    objects=[out/v.name if v.name in ('Playable.o','uzeboxVideoEngineCore.o') else v for v in objects]
    for unit in (ROOT/'src/TripletMovieSd.c',ROOT/'src/TripletMovieSdCalls.s'):
        obj=out/unit.with_suffix('.o').name
        options=flags if unit.suffix=='.c' else [*flags[:-2],'-x','assembler-with-cpp']
        subprocess.run([gcc,*options,'-c',str(unit),'-o',str(obj)],check=True);objects.append(obj)
    subprocess.run([gcc,*flags,'-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),'-Wl,-T,'+str(out/'scratch.ld'),
        '-Wl,-Tdata=0x800590,--gc-sections,-Map='+str(out/'Playable.map'),*map(str,objects),'-o',str(out/'Playable.elf')],check=True)
    for fmt,suffix in (('binary','bin'),('ihex','hex')):
        subprocess.run([tool('avr-objcopy'),'-O',fmt,'-R','.eeprom',str(out/'Playable.elf'),str(out/('Playable.'+suffix))],check=True)
    program=(out/'Playable.bin').read_bytes();assert len(program)<=61440,len(program)
    (out/'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'),'-n','-S',str(out/'Playable.elf')],text=True))
    _,symbols=load(out/'Playable.elf');original_resource=args.resource.resolve();payload=bytearray(original_resource.read_bytes())
    rows=json.loads((SOURCE/'mac-descriptors.json').read_text());first=137*4
    for i,(row,_) in enumerate(rows):
        pointer=symbols['po_mac_row_'+str(row)]//2
        payload[1024+first+i]=pointer&255;payload[1024+first+len(rows)+i]=pointer>>8
    (out/'resource.bin').write_bytes(payload)
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        staging=Path(temporary);(staging/'frames.dat').write_bytes(payload)
        (staging/'gameinfo.properties').write_text('name=PunchOut entrance fight bridge\nyear=2026\nspiram=2\ndependency=frames.dat\n')
        subprocess.run([str(ROOT.parents[1]/'bin/packrom'),str(out/'Playable.hex'),'PORASTER.UZE','gameinfo.properties'],cwd=staging,check=True,stdout=subprocess.DEVNULL)
        (staging/'PORASTER.UZE').replace(out/'PORASTER.UZE')
    cartridge=(out/'PORASTER.UZE').read_bytes()
    assert cartridge[0x199]==2 and len(cartridge)%512==0 and cartridge[61952:]==payload
    names=(out/'symbols.txt').read_text().splitlines()
    linker_metadata={'__eeprom_end','__EEPROM_REGION_LENGTH__'}
    assert not any('eeprom' in v.lower() and v.split()[-1] not in linker_metadata for v in names)
    report=dict(diagnostic_only=True,compiled_entry_fixture=True,complete_game=False,capacity=131072,
        flash=len(program),flash_free=61440-len(program),ui_bytes=symbols['__triplet_ui_end']-symbols['__triplet_ui_start'],
        heap_start=symbols['__heap_start']&65535,single_padded_uze=True,packrom_dependency=True,runtime_sidecars_required=False,
        no_eeprom_code=True,resource_path=str(original_resource.relative_to(ROOT)),
        source_resource_sha256=hashlib.sha256(original_resource.read_bytes()).hexdigest(),
        relocated_resource_sha256=hashlib.sha256(payload).hexdigest(),
        object_sha256={str(v.relative_to(ROOT)):hashlib.sha256(v.read_bytes()).hexdigest() for v in objects},
        cartridge_sha256=hashlib.sha256((out/'PORASTER.UZE').read_bytes()).hexdigest(),elf_sha256=hashlib.sha256((out/'Playable.elf').read_bytes()).hexdigest(),
        mac_compaction=mac,source_sha256={str(v.relative_to(ROOT)):hashlib.sha256(v.read_bytes()).hexdigest() for v in
        (Path(__file__),ROOT/'src/TripletMoviePlayer.inc',ROOT/'src/TripletMovieFight.inc',ROOT/'src/TripletMovieSd.c',ROOT/'src/TripletMovieSdCalls.s',out/'Playable.c',mode/'videoMode.s')})
    (out/'build.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
