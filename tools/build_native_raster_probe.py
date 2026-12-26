"""Link an isolated raster experiment using the current playable object files."""
from pathlib import Path
import shutil, subprocess, sys, re, json, struct,zlib
if '--upper-atlas' in sys.argv:sys.argv.append('--shared-atlas')
W=Path(__file__).resolve().parent
R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut');K=R.parents[1]/'kernel'
S=R/'default/playable';O=R/('default/native-compositor-prototype' if '--compose' in sys.argv else 'default/native-raster-prototype') if W.name=='tools' else W/'native-raster-build'
if '--shared-atlas' in sys.argv:O=R/'default/shared-intro-prototype' if W.name=='tools' else W/'shared-intro-build'
if '--incremental' in sys.argv:O=R/'default/native-incremental-prototype' if W.name=='tools' else W/'native-incremental-build'
if '--upper-atlas' in sys.argv:O=R/'default/upper-atlas-prototype' if W.name=='tools' else W/'upper-atlas-build'
if '--budget-only' in sys.argv:O=O.with_name(O.name+'-budget')
sys.path.insert(0,str(R/'tools'))
from avr_tools import tool
shutil.copytree(S,O,dirs_exist_ok=True)
# Never leave a copied/stale UZE looking like a successfully linked experiment.
(O/'PUNCHOUT.UZE').unlink(missing_ok=True)
s=(O/'Playable.c').read_text().replace('static PunchOutCore core;',
    'PunchOutCore core __attribute__((used,externally_visible));\n_Static_assert(sizeof(core)>=1160,"native intro row workspace");')
native_struct='typedef struct __attribute__((packed,may_alias)) { uint32_t left; uint16_t base,frames; uint8_t run,literal; } NativeState;\n#define native_state ((NativeState *)(po_lines+276))\n'
if '--shared-atlas' not in sys.argv:
 s=s.replace('static void inflate_block(void){',native_struct+'static void inflate_block(void){\n    uint16_t limit=256;\n    if(po_scene>=251){if(native_state->left<256)limit=native_state->left;native_state->left-=limit;}')
 s=s.replace('for(uint16_t i=0;i<256;){','for(uint16_t i=0;i<limit;){').replace('uint16_t n=256-i;','uint16_t n=limit-i;')
 s=s.replace('scene_read(65536UL+po_anim_start,sector+256,256);','scene_read(((uint32_t)po_bank<<16)+po_anim_start,sector+256,256);')
decoder=(R/'src/native_intro_decode.inc') if W.name=='tools' else W/'native_intro_decode.inc'
extra=''
if '--compose' in sys.argv:
 # The native path replaces the resident pixel-patch intro path. Keep normal
 # title/profile scene animation, but do not link two intro implementations.
 s=s.replace('static uint8_t anim_byte(void){return resident_intro()?inflate_byte():anim_raw();}',
             'static uint8_t anim_byte(void){return anim_raw();}')
 s=s.replace('        if(resident_intro())inflate_fight();','')
 s=re.sub(r'    if\(resident_intro\(\)\)\{\n        inflate_start.*?\n    \}', '', s, count=1, flags=re.S)
 s=re.sub(r'        if\(resident_intro\(\)\)\{\n            n=anim_byte\(\);.*?        \}else\{\n', '', s, count=1, flags=re.S)
 s=s.replace('n=anim_byte();uint16_t from=anim_word();scene_read(from,po_lines+320,n);\n        }',
             'n=anim_byte();uint16_t from=anim_word();scene_read(from,po_lines+320,n);')
 from capture_bout_intros import NES_RGB,rgb_to_uzebox332
 extra='static const uint8_t ni_colors[64] PROGMEM={'+','.join(str(rgb_to_uzebox332(v)) for v in NES_RGB)+'};\n'
 component='native_intro_incremental.inc' if '--incremental' in sys.argv else 'native_intro_compose.inc'
 extra+=((R/'src'/component) if W.name=='tools' else W/component).read_text()
if '--shared-atlas' not in sys.argv:s=s.replace('int main(void){',decoder.read_text()+'\n'+extra+'\nint main(void){')
if '--shared-atlas' in sys.argv:
 component='upper_atlas_prepare.inc' if '--upper-atlas' in sys.argv else 'shared_intro_prepare.inc'
 shared=((R/'src'/component) if W.name=='tools' else W/component).read_text()
 s=s.replace('int main(void){',shared+'\nint main(void){')
 s=s.replace('for(;;){\n        if(po_page', 'for(;;){\n        if(po_page==250){if(po_loading)shared_intro_prepare();WaitVsync(1);continue;}\n        if(po_page')
compose='if(po_scene==253)native_compose();' if extra else ''
if '--compose-benchmark' in sys.argv:
 # Diagnostic only: omit two unrelated UI routines to execute an over-budget
 # compositor. This is NOT evidence that the complete game fits flash.
 s=re.sub(r'static void title_choice\(uint8_t line\)\{.*?\n\}', 'static void title_choice(uint8_t line){}',s,count=1,flags=re.S)
 s=re.sub(r'static void scene_animate\(void\)\{.*?\n\}', 'static void scene_animate(void){}',s,count=1,flags=re.S)
if '--shared-atlas' not in sys.argv:s=s.replace('for(;;){\n        if(po_page', 'for(;;){\n        if(po_scene>=249){if(po_scene==252)native_begin();if(po_scene==251 || po_scene==252)native_step();'+compose+'WaitVsync(1);continue;}\n        if(po_page')
assert 'if(po_scene>=249)' in s or 'if(po_page==250)' in s
(O/'Playable.c').write_text(s)
v=(O/'PlayableMode/videoMode.s').read_text().replace('.Lscene:\n WAIT r19,1332',
    '.Lscene:\n cpi r20,250\n brlo .Lregular_scene\n jmp .Lnative_scene\n.Lregular_scene:\n WAIT r19,1329')
if '--shared-atlas' in sys.argv and '--upper-atlas' not in sys.argv:v=(O/'PlayableMode/videoMode.s').read_text()
if '--shared-atlas' not in sys.argv or '--upper-atlas' in sys.argv:v+='\n'+((R/'src/native_intro_raster.inc') if W.name=='tools' else W/'native_intro_raster.inc').read_text()
(O/'PlayableMode/videoMode.s').write_text(v)
flags=['-mmcu=atmega644','-DF_CPU=28636360UL','-Os','-std=gnu99','-fsigned-char','-ffreestanding','-fno-inline-small-functions','-fomit-frame-pointer','-mcall-prologues','-ffunction-sections','-fdata-sections','-flto','-DNO_EEPROM_FORMAT=1','-DPO_SPI_FIGHT_VM=0','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-DINTRO_LOGO=0','-DSOUND_MIXER=3','-DCUSTOM_MIXER_FILE="2a03_inline.s"','-DAUDIO_OUT_HSYNC_CYCLES=175','-DAUDIO_OUT_VSYNC_CYCLES=66','-DUART=0','-I'+str(O),'-I'+str(K),'-include',str(O/'PlayableStorage.h')]
def run(args):subprocess.run(args,check=True)
for source in (K/'uzeboxVideoEngineCore.s',O/'Playable.c'):
 f=flags[:-2]+['-x','assembler-with-cpp'] if source.suffix=='.s' else flags
 run([tool('avr-gcc'),*f,'-c',str(source),'-o',str(O/(source.stem+'.o'))])
names=['uzeboxVideoEngineCore','uzeboxCore','uzeboxSoundEngineCore','uzeboxVideoEngine','spiram','PlayableBootlib']
names += [p.stem for p in O.glob('PunchOut*.c')]+['Playable','PlayableStorage','PlayableAudio','PlayableAudioControls']
run([tool('avr-gcc'),*flags,'-Wl,--defsym=po_window=po_lines+265,--defsym=po_palette=0x800100,--defsym=po_commands=0x800200,-Tdata=0x800590,--gc-sections,-Map='+str(O/'Playable.map'),*[str(O/(n+'.o')) for n in names],'-o',str(O/'Playable.elf')])
nm=subprocess.check_output([tool('avr-nm'),'-n','-S',str(O/'Playable.elf')],text=True)
(O/'symbols.txt').write_text(nm)
symbols={line.split()[-1]:int(line.split()[0],16) for line in nm.splitlines() if line.split() and re.match(r'^[0-9a-fA-F]+$',line.split()[0])}
run([tool('avr-objcopy'),'--dump-section','.text='+str(O/'linked.bin'),str(O/'Playable.elf')])
linked=bytearray((O/'linked.bin').read_bytes());tile_base=symbols['po_ring_tiles']
for tile,bank in enumerate(json.loads((O/'ring-tile-banks.json').read_text())):
 base=symbols['po_ring_rows'+str(bank)]
 for y in range(8):
  at=tile_base+tile*8+y;linked[at]+=(base&255)//8
(O/'linked.bin').write_bytes(linked)
run([tool('avr-objcopy'),'--update-section','.text='+str(O/'linked.bin'),str(O/'Playable.elf')])
run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(O/'Playable.elf'),str(O/'Playable.bin')])
binary=(O/'Playable.bin').read_bytes()
print('Linked flash',len(binary),'free',61440-len(binary),flush=True)
(O/'native-link-budget.json').write_text(json.dumps(dict(flash=len(binary),flash_free=61440-len(binary),
    upper_atlas='--upper-atlas' in sys.argv,shared_atlas='--shared-atlas' in sys.argv,compositor='--compose' in sys.argv,incremental='--incremental' in sys.argv,benchmark_omitted_routines=['title_choice','scene_animate'] if '--compose-benchmark' in sys.argv else []),indent=2)+'\n')
if '--budget-only' in sys.argv:sys.exit(0)
assert len(binary)<=61440
original=(S/'PUNCHOUT.UZE').read_bytes();header=bytearray(original[:512])
struct.pack_into('<I',header,8,len(binary));struct.pack_into('<I',header,334,zlib.crc32(binary))
(O/'PUNCHOUT.UZE').write_bytes(header+binary+bytes(61440-len(binary))+original[61952:])
print('EXPERIMENTAL raster flash',len(binary),'headroom',61440-len(binary),flush=True)
(O/'native-budget.json').write_text(json.dumps(dict(flash=len(binary),flash_free=61440-len(binary),
    static_sram=symbols['__heap_start']-0x800100,core_row_workspace=0 if '--shared-atlas' in sys.argv and '--upper-atlas' not in sys.argv else 1160,
    upper_atlas='--upper-atlas' in sys.argv,shared_atlas='--shared-atlas' in sys.argv,
    compositor='--compose' in sys.argv,incremental='--incremental' in sys.argv,benchmark_omitted_routines=['title_choice','scene_animate'] if '--compose-benchmark' in sys.argv else [],
    warning='Test-only ROM: copied fight payloads retain the release Mac blitter addresses. Not a playable distribution.'),indent=2)+'\n')
