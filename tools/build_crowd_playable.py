"""Incremental 256-KiB playable crowd integration.

Keep compiled gameplay and the source atlas. Repack only shared Mac pointers
when the video kernel changes. Existing captured entrances load the fight
directly into banks 0/1 while their own data stays in banks 2/3.
"""
from pathlib import Path
import ast,hashlib,json,os,re,shutil,struct,subprocess,sys,tempfile
from avr_tools import tool
from playable_table_source import relocate
from resident_lz import pack,unpack
from crowd_layout import validate_link,validate_fight
R=Path(__file__).resolve().parents[1];P=R/'default/playable';O=R/'default/crowd-playable';W=R/'src';K=R/'kernel'
fuzz_test='--invincible-test' in sys.argv
assert not {'--hud-16','--hud-24'}<=set(sys.argv),'Choose one HUD height'
short_hud='--hud-24' not in sys.argv
fight_lines=192 if short_hud else 200
if '--stage-fuzz' in sys.argv:O=R/'default/attack-fuzz-playable'
assert not fuzz_test or '--stage-fuzz' in sys.argv,'Invincibility is restricted to the diagnostic output'
assert not fuzz_test or '--publish' not in sys.argv,'Never publish the invincible diagnostic cartridge'
assert not fuzz_test or not {'--stage-training','--training-runtime'}&set(sys.argv),'Keep the invincible cartridge in its own output directory'
training_runtime='--legacy-training' not in sys.argv
training_assets={}
if training_runtime:
    from build_training_runtime_assets import ensure_assets
    training_reports=ensure_assets()
    if '--training-runtime' in sys.argv or '--stage-training' in sys.argv:O=R/'default/training-runtime'
    O.mkdir(exist_ok=True)
    training_assets={r:(R/f'build/training-runtime-assets/SC{r-14}.DAT').read_bytes() for r in (22,23)}
O.mkdir(exist_ok=True)
if '--rebuild-crowd' in sys.argv:
    subprocess.run([sys.executable, '-B', str(R/'tools/build_crowd_assets.py'),
                    '--output', str(O)], check=True)
elif O!=R/'default/crowd-playable':
    for pattern in ('CW*.DAT', 'crowd-*.json'):
        for p in (R/'default/crowd-playable').glob(pattern):
            shutil.copyfile(p, O/p.name)
initializers=R/'build/match-initializers/validation.json'
assert initializers.exists(),'Run build_match_initializers.py first'
initializer_report=json.loads(initializers.read_text())
assert initializer_report.get('source_sha256'),'Regenerate match initializers with source hashes'
for name,digest in initializer_report.get('source_sha256',{}).items():
    assert hashlib.sha256((W/name).read_bytes()).hexdigest()==digest,('Stale match initializer',name)
for match in range(14):
    cw=(O/f'CW{match:02}.DAT').read_bytes()
    assert cw[:4]==b'PCR1' and struct.unpack_from('<H',cw,32)[0],('Missing match initializer',match)
    at=struct.unpack_from('<H',cw,32)[0];blob=(R/f'build/match-initializers/init-{match:02}.bin').read_bytes()
    assert cw[at:at+len(blob)]==blob,('Stale crowd match initializer',match)
for p in P.iterdir():
    if p.suffix=='.json' and 'validation' in p.stem:continue
    if p.is_file() and p.suffix in ('.c','.h','.s','.o','.json','.bin','.DAT'):
        shutil.copyfile(p,O/p.name)
shutil.copytree(P/'PlayableMode',O/'PlayableMode',dirs_exist_ok=True)
# Keep the captured 128-KiB base unchanged: the shipping 256-KiB path prepares
# its own common descriptors before playing the intro, including the recoil.
from build_playable_mac import ensure_block_recoil
mac_assets=ensure_block_recoil(R)
for name in ('assets.h','mac-descriptors.json','mac-animation.json','PlayableMode/mac_rows.inc'):
    shutil.copyfile(mac_assets/name,O/name)
# The inverse fade table is sparse: retain only the 64 forward colors.
header=O/'ring_assets.h'
text=header.read_text()
match=re.search(r'(po_fade_map[^=]*=\{)([^}]+)',text)
values=list(map(int,match[2].split(',')))
assert len(values) in (64,320)
text=text[:match.start(2)]+','.join(map(str,values[-64:]))+text[match.end(2):]
header.write_text(text)
from ring_palette_resource import extract_palette
ring_header,ring_palette=extract_palette(header.read_text())
header.write_text(ring_header)
s=(P/'Playable.c').read_text()
# Read presentation/runtime code from source while retaining the expensive
# captured atlas. Relinking must not silently restore an older scene flow.
a=s.index('/* Screen resources replace SPI contents');b=s.index('static void load_opponent(void){',a)
scenes=(W/'playable_scenes.inc').read_text().replace('/* RESIDENT_INFLATER */',
    (W/'resident_inflate.inc').read_text()+(W/'spi_ring_load.inc').read_text())
s=s[:a]+scenes+'\n'+s[b:]
a=s.index('static uint8_t buttons(')
s=s[:a]+(W/'playable_main.inc').read_text()
old_fade='    memcpy_P(core.ram+496,po_fade_map,320);'
if old_fade in s:
    source=(W/'playable_scenes.inc').read_text()
    a=source.index('    /* Rebuild the sparse inverse map')
    b=source.index('    uint8_t limit=64;',a)
    s=s.replace(old_fade,source[a:b].rstrip())

s='#define PO_COMPACT_HUD 1\n'+('#define PO_HUD_ROWS 16\n' if short_hud else '')+s
# Keep the complete 32-row crowd strip and original fighter coordinates.
# The 16-row PNG omits POINTS/ROUND; --hud-24 retains the previous layout.
fight_display='po_loading=0;po_enabled=1;SetRenderingParameters(16,232);\n}\nstatic uint8_t buttons('
assert fight_display in s
s=s.replace(fight_display,fight_display.replace('(16,232)',f'(31,{fight_lines})').replace('po_enabled=1;','po_enabled=!po_buffered;'),1)
a=s.index('/* Shared SD resource loader:');b=s.index('/* Screen resources replace SPI contents',a)
s=s[:a]+(W/'playable_runtime.inc').read_text()+'\n'+s[b:]
s=s.replace('core.input_now=buttons(held);core.mac_vm.last_input_pressed=0;',
            'core.input_now=buttons(held);PO_MenuInput(core.ram+0xD2,core.input_now);')
if fuzz_test:
    needle='PO_SetInput(&core,buttons(held));PO_Frame(&core,0);++po_ticks;'
    assert needle in s
    s=s.replace(needle,'PO_SetInput(&core,buttons(held));__asm__ __volatile__(".global po_fuzz_frame_begin\\npo_fuzz_frame_begin:":::"memory");PO_Frame(&core,0);__asm__ __volatile__(".global po_fuzz_frame_end\\npo_fuzz_frame_end:":::"memory");++po_ticks;')
if 'po_intro_patch_done' not in s:
    s=s.replace('if(!n){po_anim_due=anim_word();return;}',
        'if(!n){po_anim_due=anim_word();__asm__ __volatile__(".global po_intro_patch_done\\npo_intro_patch_done:":::"memory");return;}')
s=s.replace('static uint32_t descriptor_base,audio_base;','static uint32_t descriptor_base;')
s=s.replace('audio_base=dword(sector+36);','')
s=s.replace('PO_AudioInit(audio_base);','PO_AudioInit(24576);')
# The entire ring/glyph image is provably within bank 1 in all fighter files.
# Use bank-relative addresses for this frequently called HUD path.
s=s.replace('uint32_t po_ring_base;','uint16_t po_ring_base;')
s=s.replace('static void ring_read(uint32_t address,','static void ring_read(uint16_t address,')
s=s.replace('SpiRamReadInto(address>>16,address,data,size)','SpiRamReadInto(1,address,data,size)')
# The HUD's small reads can share the same assembly retry loop as crowd
# rendering; avoid inlining another copy around each SPI transfer.
a=s.index('static void ring_read(');b=s.index('\n}',a)+2
s=s[:a]+'''extern void CrowdRead(uint8_t bank,uint16_t address,void *data,uint16_t size);
static void ring_read(uint16_t address,void *data,uint8_t size){
    CrowdRead(1,address,data,size);
}'''+s[b:]
s=s.replace('uint32_t address=po_ring_base+','uint16_t address=po_ring_base+')
s=s.replace('uint32_t glyph=po_ring_base+','uint16_t glyph=po_ring_base+')
s=s.replace('SpiRamWriteFrom(address>>16,address,pixels,count)','SpiRamWriteFrom(1,address,pixels,count)')
s=s.replace('#define ring_last ((uint8_t *)((uint16_t)po_ring_palette<<8)+PO_RING_COLORS)',
            '#define ring_last ((uint8_t *)&po_storage+594)')
# The exported fight resources keep both compressed sources in bank 1.
# Validate that invariant when packing; use offsets throughout ring setup.
s=s.replace('ring_init(uint32_t source,uint32_t destination)',
            'ring_init(uint16_t source,uint16_t destination)')
s=s.replace('inflate_start(source+4,destination,0);po_anim=source+4;po_bank=destination>>16;',
            'inflate_start(source+4,destination,0);po_bank=1;')
s=s.replace('uint32_t ring_source=dword(sector+40),mac_source=dword(sector+44);',
            'uint16_t ring_source=word(sector+40),mac_source=word(sector+44);')
s=s.replace('uint32_t ring=dword(sector+40),common=dword(sector+44);',
            'uint16_t ring=word(sector+40),common=word(sector+44);')
s=s.replace('inflate_start(mac_source,0,0);po_anim=mac_source;', 'inflate_start(mac_source,0,0);')
s=s.replace('inflate_start(common,0,0);po_anim=common;', 'inflate_start(common,0,0);')
a=s.index('static void ring_restore(void){');b=s.index('\n}',a)+2
s=s[:a]+'''extern void CrowdRead(uint8_t bank,uint16_t address,void *data,uint16_t size);
extern void CrowdPaletteBody(void),CrowdPaletteShadow(void),CrowdPaletteFill(void);
extern uint8_t po_ring_lookup[];
static void ring_restore(void){
    uint8_t *palette=po_ring_lookup;
    po_ring_palette=(uint16_t)palette>>8;
    CrowdPaletteBody();
    /* The 324 original palette bytes end every crowd fight resource. The
     * fight image resides at SPI address 32768 and its size is in its header.
     * All crowd fight resources place this tail entirely in bank 1. */
    uint16_t size;scene_read(32772,&size,2);
    uint16_t address=size+32768-324;
    CrowdRead(1,address,palette+64,108);
    CrowdRead(1,address+108,palette-192,108);
    CrowdRead(1,address+216,po_palette+64,108);
    CrowdPaletteShadow();
    po_mac_fade[0]=114;po_mac_fade[1]=183;po_mac_fade[2]=23;po_mac_fade[3]=255;
    if(!po_buffered)memset(ring_last,255,25);
}'''+s[b:]
palette_fill='for(uint16_t i=0;i<256;++i)po_palette[i]=sector[48+(i>>4)];'
assert palette_fill in s
s=s.replace(palette_fill,'CrowdPaletteFill();',1)
# PO_RingGlyph consumes and emits the resident codes directly. Its assembly
# folds the crowd palette offset into its existing lookups and stores.
assert 'pixels[i]+=64;' not in s and 'pixels[i]-=64;' not in s
s=s.replace('if(po_spi_banks<2)fail(2);','if(po_spi_banks<4)fail(2);')
s=s.replace('static void prepare(void){',(W/'playable_crowd.inc').read_text()+'\nstatic void prepare(void){\n    crowd_prepare();',1)
s=s.replace('PO_StartMatch(&core,po_opponent);','crowd_start_match();')
s=s.replace('if(!resident)resource_load(bytes,32768);','if(!resident){resource_load(bytes,32768);crowd_load();}')
s=s.replace('        inflate_fight();\n        SpiRamReadInto(0,32768,sector,512);',
'''        resource_open(po_opponent);resource_load(dword(sector+4),32768);crowd_load();
        SpiRamReadInto(0,32768,sector,512);''')
s=s.replace('ring_init(ring,common);po_fast_ready=1;','ring_init(ring,common);crowd_init();po_fast_ready=1;')
s=s.replace('if(po_fast_ready)ring_restore();else ring_init(ring_source,mac_source);po_fast_ready=0;',
'''if(po_fast_ready)ring_restore();else ring_init(ring_source,mac_source);
    if(!po_fast_ready)crowd_init();
    crowd_cache_reset();po_fast_ready=0;''')
# Buffered entrances already initialized their clean crowd and live HUD.
# Publish only the final, restored round state, avoiding a throwaway frame.
s=s.replace('po_scene_bank=0;hud();prepare();','po_scene_bank=0;if(!po_buffered){hud();prepare();}')
s=s.replace('{uint16_t frame=GetVsyncCounter();while(GetVsyncCounter()==frame);}',
            'if(!po_buffered){uint16_t frame=GetVsyncCounter();while(GetVsyncCounter()==frame);}')
s=s.replace('position();hud();ClearVsyncFlag();WaitVsync(1);prepare();',
'''position();hud();prepare();
        __asm__ __volatile__(".global po_crowd_frame_done\\npo_crowd_frame_done:":::"memory");''')
# Fade the actual three top columns, their IRQ shadow and body colors.
s=s.replace('fade_span(p,PO_RING_COLORS,limit);fade_span(p+144,PO_RING_COLORS,limit);fade_span(p+256,PO_RING_COLORS,limit);',
'''fade_span(p+64,192,limit);
            fade_span(p-192,192,limit);
            fade_span((uint8_t*)&po_storage+552,42,limit);''')
if training_runtime:
    a=s.index('static __attribute__((noinline)) void scene_read(');b=s.index('\n}',a)+2
    s=s[:a]+'extern void scene_read(uint32_t address,void *to,uint16_t n);'+s[b:]
    # Share the local kernel's SPI ABI with the tested assembly cache reader.
    a=s.index('uint8_t anim_raw(void){');b=s.index('\n}',a)+2
    s=s[:a]+s[b:]
    s=s.replace('static __uint24 po_anim;','__uint24 po_anim;')
    s=s.replace('static uint16_t po_anim_due,po_anim_start;','static uint16_t po_anim_due;uint16_t po_anim_start;')
    s=s.replace('static uint8_t po_anim_index,po_anim_ahead;','uint8_t po_anim_index,po_anim_ahead;')
    s=s.replace('uint8_t anim_raw(void) __attribute__',
        (W/'training_runtime.inc').read_text()+'\nuint8_t anim_raw(void) __attribute__',1)
    s=s.replace('    po_loading=0;po_enabled=1;SetRenderingParameters(16,232);',
        f'    uint8_t compact=resident_intro() || po_buffered;po_loading=0;po_enabled=1;SetRenderingParameters(compact?32:16,compact?{fight_lines}:(uint8_t)(po_scene-22)<2?1:232);',1)
    s=s.replace('        if(to==65532){',
        '''        if(to==65531 && !po_buffered){
            core.ram[512+19]=po_epoch-1;
            while(TrainingRow(core.ram+512)!=160)PO_AudioService();
            po_anim-=(uint8_t)-po_anim_index;po_anim_index=0;
            ClearVsyncFlag();WaitVsync(1);continue;
        }
        if(to==65532){''',1)
    a=s.index('static void scene_animate(void){');b=s.index('\n}',a)+2
    animate=s[a:b].replace('    uint16_t previous=0;',
        '    uint8_t *pixels=resident_intro()?po_lines+320:sector+384;\n    uint16_t previous=0;')
    animate=animate.replace('po_lines[320+i++]','pixels[i++]').replace('po_lines+320+i','pixels+i').replace('po_lines+320,n','pixels,n')
    s=s[:a]+animate+s[b:]
    assert 'while(TrainingRow(core.ram+512)!=160)' in s
(O/'Playable.c').write_text(s)
if training_runtime:(O/'training-assets.json').write_text(json.dumps(training_reports,indent=2)+'\n')
v=(P/'PlayableMode/videoMode.s').read_text()
v=v.replace(' .space 12,0\n #include "PlayableMode/mac_rows.inc"',' #include "PlayableMode/mac_rows.inc"',1)
if training_runtime:
    assert ' ldi r20,232\n mov r14,r20' in v
    v=v.replace(' ldi r20,232\n mov r14,r20',' lds r14,render_lines_count',1)
a=v.index('.Ltop:');b=v.index('.Lbody:',a)
v=v[:a]+(W/'crowd_bridge_video.inc').read_text()+(W/'crowd_ring_video.inc').read_text()+'\n'+v[b:]
v=v.replace(' ldi r19,64\n.Lclear_lines:\n .rept 7',' ldi r19,32\n.Lclear_lines:\n .rept 14')
v=v.replace(' WAIT r19,133\n',' .set .Lcrowd_shadow_index,0\n CROWD_TOP_PALETTE\n WAIT r19,55\n',1)
assert 'CROWD_TOP_PALETTE' in v and 'ldi r19,32' in v
v=(W/'crowd_palette_video.inc').read_text()+'\n'+v
# r10 retains logical crowd/fighter coordinates. A later start shortens only
# the HUD; the crowd switch remains 48 and the body still stops at 224.
assert 'clr r10\n lds r11,po_blue' in v
v=v.replace('WAIT r19,4\n clr r10\n lds r11,po_blue',
            f'WAIT r19,3\n ldi r20,{32 if short_hud else 24}\n mov r10,r20\n lds r11,po_blue',1)
# Keep logical coordinates; stop after row 223 instead of drawing eight floor rows.
assert 'cpi r20,232\n breq .Lend' in v
v=v.replace('cpi r20,232\n breq .Lend','cpi r20,224\n breq .Lend',1)
(O/'PlayableMode/videoMode.s').write_text(v)
m=ast.parse((R/'tools/build_playable.py').read_text());node=next(n for n in m.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets));flags=eval(compile(ast.Expression(node.value),'flags','eval'))
if training_runtime:
    # The scene, fight-table and audio paths can share the same epoch-safe
    # assembly reader. Recompile these units from source so staged builds
    # cannot silently reuse older objects from the base asset cache.
    flags.insert(0,'-DPO_SHARED_SCENE_READ=1')
    for name in ('PlayableStorage.c','PlayableAudio.c'):
        shutil.copyfile(W/name,O/name)
        run_source=[tool('avr-gcc'),*flags,'-c',str(O/name),'-o',str(O/(Path(name).stem+'.o'))]
        subprocess.run(run_source,check=True)
def run(a):subprocess.run(a,check=True)
referee = W / 'PunchOutRefereeVM.c'
table_symbols = json.loads((P / 'table_records.json').read_text())['symbols']
(O / referee.name).write_text(relocate(referee, table_symbols))
run([tool('avr-gcc'), *flags, '-c', str(O / referee.name),
     '-o', str(O / referee.with_suffix('.o').name)])
if fuzz_test:
    core=(O/'PunchOutCore.c').read_text();needle='static void FightHitRules(PunchOutCore *po)\n{'
    assert needle in core
    core=core.replace(needle,'volatile uint16_t po_fuzz_suppressed;\n'+needle+'\n    if(PO_RamRead8(po,0x98)&128){++po_fuzz_suppressed;PO_RamWrite8(po,0x98,2);PO_RamWrite8(po,0xBD,2);PO_RamWrite8(po,0xB4,0);PO_RamWrite8(po,0xB5,0);}\n',1)
    (O/'PunchOutCore.c').write_text(core)
    run([tool('avr-gcc'),*flags,'-c',str(O/'PunchOutCore.c'),'-o',str(O/'PunchOutCore.o')])
# Recompile all local kernel units: the base cache may predate this fork.
for p in (*[K/n for n in ('uzeboxVideoEngineCore.s','uzeboxCore.c','uzeboxSoundEngineCore.s','uzeboxVideoEngine.c','spiram.s')],W/'PlayablePublish.s',W/'PlayableMacPublish.s',W/'PlayableHud.s',O/'Playable.c'):
    f=flags[:-2]+['-x','assembler-with-cpp'] if p.suffix=='.s' else flags
    if p.name=='PlayableHud.s':
        shutil.copyfile(p,O/p.name)
        f=['-DPO_RING_CODE_OFFSET=64',*f]
    run([tool('avr-gcc'),*f,'-c',str(p),'-o',str(O/(p.stem+'.o'))])
run([tool('avr-gcc'),*flags[:-2],'-x','assembler-with-cpp','-c',str(W/'CrowdBlend.s'),'-o',str(O/'CrowdBlend.o')])
if training_runtime:
    run([tool('avr-gcc'),*flags[:-2],'-x','assembler-with-cpp','-c',str(W/'TrainingRow.s'),'-o',str(O/'TrainingRow.o')])
    shutil.copyfile(W/'PlayableAnim.s',O/'PlayableAnim.s')
    run([tool('avr-gcc'),*flags[:-2],'-x','assembler-with-cpp','-c',str(O/'PlayableAnim.s'),'-o',str(O/'PlayableAnim.o')])
sources=[K/n for n in ('uzeboxVideoEngineCore.s','uzeboxCore.c','uzeboxSoundEngineCore.s','uzeboxVideoEngine.c','spiram.s')]+[W/n for n in ('PlayableBootlib.s','PlayablePose.s','PlayablePublish.s','PlayableMacPublish.s','PlayableHud.s','CrowdBlend.s')]+sorted(O.glob('PunchOut*.c'))+[O/'Playable.c',O/'PlayableStorage.c',O/'PlayableAudio.c',O/'PlayableAudioControls.s']
if training_runtime:sources.extend((W/'TrainingRow.s',W/'PlayableAnim.s'))
run([tool('avr-gcc'),*flags,'-Wl,--defsym=po_window=po_lines+265,--defsym=po_palette=0x800100,--defsym=po_commands=0x800200,--defsym=po_crowd_front=po_storage+536,-Tdata=0x800590,--gc-sections,-Map='+str(O/'Playable.map'),'-Wl,-T,'+str(W/'crowd_layout.ld'),*[str(O/(p.stem+'.o')) for p in sources],'-o',str(O/'Playable.elf')])
nm=subprocess.check_output([tool('avr-nm'),'-n','-S',str(O/'Playable.elf')],text=True);(O/'symbols.txt').write_text(nm)
symbols={l.split()[-1]:int(l.split()[0],16) for l in nm.splitlines() if l.split() and re.match(r'^[0-9a-fA-F]+$',l.split()[0])}
storage_bytes=next(int(l.split()[1],16) for l in nm.splitlines() if len(l.split())==4 and l.split()[-1]=='po_storage')
validate_link(symbols,storage_bytes)
run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(O/'Playable.elf'),str(O/'Playable.bin')])
size=subprocess.check_output([tool('avr-size'),'-A',str(O/'Playable.elf')],text=True);sections={l.split()[0]:int(l.split()[1]) for l in size.splitlines() if l.startswith('.')}
flash=sections['.text']+sections['.data'];ram=1168+sections['.data']+sections['.bss']+sections.get('.noinit',0);print('CROWD PLAYABLE',flash,ram,flush=True)
if '--budget-only' in sys.argv:sys.exit(0)
assert flash<=61440 and ram<3900
# Repoint the common animation planes without changing one pixel or frame.
row_data=json.loads((O/'mac-descriptors.json').read_text());meta=json.loads((O/'mac-animation.json').read_text())['poses']
addresses=[symbols['po_mac_row_'+str(row)]//2 for row,x in row_data]
mac_prefix=bytearray(len(meta)*4)
mac_prefix+=bytes(a&255 for a in addresses)+bytes(a>>8 for a in addresses)+bytes(x for row,x in row_data)
for i,m in enumerate(meta):struct.pack_into('<HBB',mac_prefix,i*4,len(meta)*4+m['start'],m['origin'],m['height'])
assert len(mac_prefix)<=12288
mac_prefix+=bytes(12288-len(mac_prefix))
directory=bytearray(512);directory[:4]=b'PFB1';directory[4:8]=bytes((14,82,14,4));payload=bytearray()
common_cache={}
from complete_result_assets import ensure_assets as result_assets,fade_audio
result_overrides=result_assets()
from complete_ending_assets import ensure_assets as ending_assets
result_overrides.update(ending_assets())
from build_round_return_assets import ensure_assets as return_assets
from round_card_assets import append as append_round_card
round_returns=return_assets()
from crowd_ready_rows import place as place_ready_rows
entrances=json.loads((P/'resident-entrances.json').read_text());ready_reports=[]
def unpack_padded(data,expected):
    try:return unpack(data,expected)
    except AssertionError as error:
        produced,wanted,consumed,total=error.args[0]
        assert produced==wanted==expected and total==len(data)
        return unpack(data[:consumed],expected)
for match in range(14):
    pf=bytearray((P/f'PF{match:02}.DAT').read_bytes());at=struct.unpack_from('<I',pf,44)[0]-32768
    assert struct.unpack_from('<I',pf,36)[0]==24576
    assert 65536<=32768+at and 32768+at+7168<=131072
    common=bytearray(unpack_padded(pf[at:],pf[20]*256))
    common[:12288]=mac_prefix
    common=bytearray(fade_audio(common));pf[20]=len(common)//256
    key=bytes(common)
    if key not in common_cache:common_cache[key]=pack(key,15)
    packed=common_cache[key];assert unpack(packed,len(common))==common
    ring=struct.unpack_from('<I',pf,40)[0]-32768
    ring_bytes,blocks=struct.unpack_from('<HH',pf,ring)
    raw=bytearray(unpack(pf[ring+4:ring+ring_bytes],blocks*256))
    if short_hud:
        from compact_hud import crop_ring
        lookup=json.loads((P/'ring-spi-report.json').read_text())['lookup']
        raw=bytearray(crop_ring(raw,lookup))
    else:raw[:24*80]=raw[20*80:44*80]
    raw[:6400]=bytes(v+64 for v in raw[:6400])
    ring_packed=pack(bytes(raw),15)
    prefix=pf[:ring]+struct.pack('<HH',4+len(ring_packed),blocks)+ring_packed
    struct.pack_into('<I',prefix,44,32768+len(prefix))
    pf=prefix+packed;pf+=pf[-1:]*((-len(pf))%512);struct.pack_into('<I',pf,4,len(pf))
    pf,cw,report=place_ready_rows(match,pf,bytearray((O/f'CW{match:02}.DAT').read_bytes()),(P/f'PF{match:02}.DAT').read_bytes(),entrances[match])
    # One sector holds the unmodified ring lookup pages. Place it after all
    # fight rows so ready-row pointers never need adjustment; ring_init must
    # not overwrite the tail when it expands the common framebuffer.
    assert len(ring_palette)==324
    pf+=bytes(512-len(ring_palette))+ring_palette
    struct.pack_into('<I',pf,4,len(pf))
    common_offset=struct.unpack_from('<I',pf,44)[0]-32768
    assert len(pf)-len(ring_palette)>=common_offset+7168
    assert len(pf)>=32768+len(ring_palette) and len(pf)<=98304
    report['fight_resource_bytes']=len(pf);report['ring_palette_bytes']=len(ring_palette)
    ready_reports.append(report);(O/f'CW{match:02}.DAT').write_bytes(cw)
    asset_path=O/f'crowd-{match:02}.json'
    if asset_path.exists():
        asset=json.loads(asset_path.read_text());asset['base_bytes']=struct.unpack_from('<I',cw,36)[0]
        asset['bytes']=len(cw);asset['ready_row_bytes']=report['ready_row_bytes']
        asset_path.write_text(json.dumps(asset,indent=2))
    assert len(pf)<=98304;(O/f'PF{match:02}.DAT').write_bytes(pf)
    validate_fight(match,pf)
    struct.pack_into('<HH',directory,8+match*4,122+len(payload)//512,len(pf)//512);payload+=pf
base=(P/'PUNCHOUT.UZE').read_bytes();old_directory=base[61952:62464]
(O/'ready-rows.json').write_text(json.dumps(ready_reports,indent=2))
(O/'crowd-assets.json').write_text(json.dumps([json.loads((O/f'crowd-{m:02}.json').read_text()) for m in range(14)],indent=2))
run([sys.executable,'-B',str(R/'tools/test_crowd_ready_rows.py'),'--output',str(O)])
from resident_round_return_assets import ensure_assets as resident_return_assets
round_returns=resident_return_assets(O)
for resource in range(14,114):
    sector,count=struct.unpack_from('<HH',old_directory,8+resource*4)
    if not count:continue
    data=(O/f'CW{resource-96:02}.DAT').read_bytes() if 96<=resource<110 else base[sector*512:(sector+count)*512]
    if resource in result_overrides:
        data=result_overrides[resource];(O/f'SC{resource-14}.DAT').write_bytes(data)
    if 53<=resource<81:
        rn=2 if resource<67 else 3;match=resource-(53 if rn==2 else 67)
        data=append_round_card(data,rn)+round_returns[match,rn]
        (O/f'SC{resource-14}.DAT').write_bytes(data)
    if 82<=resource<96:
        from compact_bout_intros import compact_intro
        data=compact_intro(data,16 if short_hud else 24)
        (O/f'SC{resource-14}.DAT').write_bytes(data)
    if resource in training_assets:
        from build_training_runtime_assets import finalize
        data=finalize(training_assets[resource],symbols)
        (O/f'SC{resource-14}.DAT').write_bytes(data)
    elif resource in (22,23):
        from training_parallax import add_parallax
        if data[280:284]!=b'PRL1':data,_=add_parallax(data)
        (O/f'SC{resource-14}.DAT').write_bytes(data)
    assert len(data)%512==0
    struct.pack_into('<HH',directory,8+resource*4,122+len(payload)//512,len(data)//512);payload+=data
scene_metadata=json.loads((O/'scenes.json').read_text())
for entry in scene_metadata:
    if entry['resource'] in (22,23):
        entry.update(bytes=len((O/f"SC{entry['resource']-14}.DAT").read_bytes()),parallax=True)
    if 53<=entry['resource']<81:
        blob=(O/f"SC{entry['resource']-14}.DAT").read_bytes();coach=struct.unpack_from('<I',blob,4)[0]
        entry.update(bytes=len(blob),coach_bytes=coach,return_bytes=len(blob)-coach,round_card=True,buffered_return=True,next=8)
    if entry['resource'] in result_overrides:
        entry.update(bytes=len(result_overrides[entry['resource']]))
        if entry['resource']<19:entry.update(result_format='RES1',native_result=True)
        else:
            entry.pop('result_format',None);entry.pop('native_result',None)
            entry.update(ending_format='END2',native_ending=True)
(O/'scenes.json').write_text(json.dumps(scene_metadata,indent=2))
# The resource directory begins at SD sector 121, immediately after the
# 512-byte header and the 60 KiB application area.
default_packrom = (R.parents[1] / 'tools/packrom/packrom.exe' if os.name == 'nt'
                   else R.parents[1] / 'bin/packrom')
packrom = Path(os.environ.get('PACKROM') or default_packrom).resolve()
with tempfile.TemporaryDirectory(dir=O) as temp:
    staging = Path(temp)
    run([tool('avr-objcopy'), '-O', 'ihex', '-R', '.eeprom',
         str(O / 'Playable.elf'), str(staging / 'Playable.hex')])
    (staging / 'assets.dat').write_bytes(directory + payload)
    (staging / 'gameinfo.properties').write_text(
        'name=PunchOut Playable Build\nyear=2026\nspiram=4\ndependency=assets.dat\n')
    subprocess.run([str(packrom), 'Playable.hex', 'PUNCHOUT.UZE', 'gameinfo.properties'],
                   cwd=staging, check=True)
    cartridge = (staging / 'PUNCHOUT.UZE').read_bytes()
    binary = (O / 'Playable.bin').read_bytes()
    assert struct.unpack_from('<I', cartridge, 8)[0] == flash
    assert cartridge[512:512 + flash] == binary
    assert struct.unpack_from('<I', cartridge, 0x195)[0] == len(directory) + len(payload)
    assert cartridge[0x199] == 4
    assert cartridge[512 + 61440:] == directory + payload
    (staging / 'PUNCHOUT.UZE').replace(O / 'PUNCHOUT.UZE')
budget=dict(flash=flash,ram=ram,flash_free=61440-flash,ram_before_stack=4096-ram,spi_capacity=262144,display_lines=fight_lines,hud_rows=16 if short_hud else 24,first_render_line=31,first_visible_line=32,hidden_prefetch_lines=1,
    assembly_scene_reader=training_runtime,sector_resource_loader=True,
    complete_results=True,
    complete_round_returns=True,
    resident_round_returns=True,
    prepared_round_returns=True,
    assembly_palette_copy=True,assembly_hud_code_offset=True,
    linked_layout_checks=True,
    fixed_ring_bank=True,
    spi_fight_vm=any(name.startswith('PO_FightBytecodeRun') for name in symbols),
    intro_movies_retained=True,elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
if fuzz_test:budget['diagnostic_invincibility']=True;budget['not_for_release']=True
(O/'budget.json').write_text(json.dumps(budget,indent=2))
if '--publish' in sys.argv:shutil.copyfile(O/'PUNCHOUT.UZE',R/'default/PUNCHOUT.UZE')
print(json.dumps(budget),flush=True)
