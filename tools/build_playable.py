from pathlib import Path
import subprocess,json,struct,zlib,shutil,re
R=Path(__file__).resolve().parents[1]; O=R/'default/playable';W=R/'src'
from avr_tools import tool
K=R/'kernel'
def run(a):subprocess.run(a,check=True)
import sys
print(subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],flush=True)
for script in (() if '--code-only' in sys.argv else ('build_fight_bytecode.py','extract_playable_audio.py','extract_playable_missing_poses.py','build_playable_tables.py','build_playable_assets.py','build_screen_assets.py','build_playable_scenes.py','build_result_scenes.py','build_bout_intros.py')):
 if script=='build_playable_assets.py':run([sys.executable,'-B',str(R/'tools/extract_playable_missing_poses.py'),'--knockdown'])
 run([sys.executable,'-B',str(R/'tools'/script)]+(['--native-fight-vm' if '--native-fight-vm' in sys.argv else '--spi-fight-vm'] if script=='build_playable_assets.py' else []))

for n in ('PlayableStorage.h','PlayableStorage.c','PlayableAudio.c','PlayableAudio.h','PlayableAudioControls.s','2a03_inline.s'):shutil.copyfile(W/n,O/n)
# Always restore the packed headers, including incremental builds after probes.
for header in W.glob('*.h'):
 content=header.read_text()
 if header.name=='PunchOutCore.h':content=content.replace('u8 ram[PO_RAM_SIZE];','u8 ram[PO_PACKED_BYTES];')
 (O/header.name).write_text(content)
# Same timing and blitters as the gallery; six-byte commands pack address bit 16 into the X byte.
mode=O/'PlayableMode';mode.mkdir(exist_ok=True)
for n in ('videoMode.c','videoMode.h','wide_pixels.inc','mac_rows.inc'):shutil.copyfile(R/'src/RealtimeMode'/n,mode/n)
(mode/'videoMode.h').write_text((mode/'videoMode.h').read_text().replace('[152][9]','[152][6]'))
s=(R/'src/RealtimeMode/videoMode.def.h').read_text().replace('RealtimeMode','PlayableMode');(mode/'videoMode.def.h').write_text(s)
s=(R/'src/RealtimeMode/videoMode.s').read_text().replace('RealtimeMode','PlayableMode')
s=s.replace('ld r22,Z+\n ld r0,Z+','lds r22,po_side_address\n lds r0,po_side_address+1')
s=s.replace(' ld r23,Z+\n ld r9,Z+', ' ld r22,Z+\n bst r22,7\n andi r22,127\n subi r22,-16\n mov r9,r22\n clr r23\n bld r23,0')
s=s.replace(' lds r22,po_side_address\n lds r0,po_side_address+1\n','')
s=s.replace('.Lend:\n nop\n call hsync_pulse','.Lend:\n nop\n call hsync_pulse\n lds ZL,po_epoch\n inc ZL\n sts po_epoch,ZL')
# Custom visible hook uses the mixer's idle front porch to fetch row commands.
start=s.index(' movw ZL,r14',s.index('.Lbody:'))
end=s.index(' .rept 8',start)
prefix=s[start:end].replace(' movw YL,r12\n','')
# Save the clear pointer across the APU's Z/r0 scratch.
prefix=prefix.replace(' sbi _SFR_IO_ADDR(PORTA),4',' movw YL,ZL\n sbi _SFR_IO_ADDR(PORTA),4')
s=s[:start]+' movw ZL,YL\n movw YL,r12\n'+s[end:]
a=s.index(' .rept 8',s.index('.Lbody:'));b=s.index(' WAIT r19,3',a)
s=s[:a]+' #include "PlayableMode/packed_pixels.inc"\n'+s[b:]
from generate_packed_pixels import build_packed_pixels
build_packed_pixels(mode/'packed_pixels.inc')
s=s.replace('.Lbody:\n call hsync_pulse','.Lbody:\n call po_body_hsync')
s=s.replace('WAIT r19,197','WAIT r19,166').replace('WAIT r19,651','WAIT r19,620')
mix=(W/'2a03_inline.s').read_text()
body=mix[mix.index('\tldi  ZL, 0x80'):mix.rindex('\n3:')]
visible='\n.global po_body_hsync\npo_body_hsync:\n cbi _SFR_IO_ADDR(SYNC_PORT),SYNC_PIN\n ldi ZL,2\n rjmp .\n call po_body_sound\n lds ZL,sync_pulse\n dec ZL\n sts sync_pulse,ZL\n ret\npo_body_sound:\n lds r0,ApuLastSample\n sts _SFR_MEM_ADDR(OCR2A),r0\n APU_WAIT_CYCLES 5\n'+prefix+' st Y+,r11\n st Y+,r11\n st Y+,r11\n st Y+,r11\n APU_WAIT_CYCLES 3\n'+body
(O/'2a03_inline.s').write_text(mix+visible)
# Shared RGB rows: tile descriptors hold eight row IDs. Two tiles per loop
# amortize its branch; both palettes retain the original 1820-clock scanline.
from build_playable_ring import build as build_ring
build_ring(R,O)
from build_spi_ring import build as build_spi_ring
build_spi_ring(R,O)
s=s.replace(' lsl r21\n lsl r21\n lsl r21\n','')
a=s.index(' .rept 30');b=s.index(' .endr',a)+len(' .endr')
setup=""" ldi r22,8
 ldi r23,hi8(po_ring_rows0)
 mov r20,r10
 cpi r20,48
 brlo 1f
 ldi r23,hi8(po_ring_rows1)
1:
 lpm r0,Z
 mul r0,r22
 movw ZL,r0
 add ZH,r23
"""
regs=[6,7,8,9,16,17,18,19]
setup+=''.join(' lpm r%d,Z+\n'%r for r in regs)
setup+=' ldi YL,15\n.Lringtiles:\n'
spares=['ld r24,X+\n ld r25,X+\n or r24,r21','movw ZL,r24\n lpm r0,Z','mul r0,r22\n movw ZL,r0\n add ZH,r23','lpm r6,Z+\n lpm r7,Z+','lpm r8,Z+','lpm r9,Z+\n lpm r16,Z+','lpm r17,Z+','lpm r18,Z+\n lpm r19,Z+']
pixels=''
for _ in range(2):
 for r,spare in zip(regs,spares):pixels+=' out VIDEO_PORT,r%d\n '%r+spare+'\n'
pixels+=' dec YL\n brne .Lringtiles\n nop\n'
s=s[:a]+setup+pixels+s[b:]
# 80 top rows use 1395 pixel clocks, centered against the 1320-clock fight.
# Balance the palette branch explicitly; preserve the 1820-clock line.
s=s.replace(' brlo 1f\n ldi r23,hi8(po_ring_rows1)\n1:', ' brlo 1f\n ldi r23,hi8(po_ring_rows1)\n rjmp 2f\n1:\n nop\n nop\n2:')
s=s.replace('WAIT r19,166','WAIT r19,96').replace('WAIT r19,104','WAIT r19,60')
s=s.replace(' icall',' lds r18,po_mac_fade+3\n lds r19,po_mac_fade+1\n lds r20,po_mac_fade+2\n icall')
# Packed region +10, front porch -2, removed discard restore -2:
# increase top start by 8 cycles and balance both scanline tails.
s=s.replace('WAIT r19,96','WAIT r19,104').replace('WAIT r19,60','WAIT r19,54')
s=s.replace('WAIT r19,12','WAIT r19,2')
# Balanced mode selection preserves the existing fight entry timing.
s=s.replace('.Lactive:\n WAIT r19,1326','.Lactive:\n lds r20,po_scene\n tst r20\n breq .Lfight_active\n jmp .Lscene\n.Lfight_active:\n WAIT r19,1321')
s=s.replace(' lds r2,po_short\n ldi r16,lo8(po_discard)\n ldi r17,hi8(po_discard)', ' WAIT r19,4')
# Match the six-clock scene width. Move 120 clocks of body preparation
# into scanout; the final pair consumes four former tail-wait clocks.
# The HUD loop gains three clocks per 16 pixels (45 per row).
s=s.replace('WAIT r19,104','WAIT r19,13').replace('WAIT r19,54','WAIT r19,100')
s=s.replace(' dec YL\n brne .Lringtiles',' nop\n nop\n nop\n dec YL\n brne .Lringtiles')
s=s.replace('#include "PlayableMode/packed_pixels.inc"\n WAIT r19,3','#include "PlayableMode/packed_pixels.inc"').replace('WAIT r19,2\n inc r10','inc r10')
s=s.replace('.Lend:\n nop\n call hsync_pulse','.Lend:\n nop\n.Lend_sync:\n call hsync_pulse')
# Replace the flash tile scanout with a continuous resident SPI framebuffer.
a=s.index('.Ltop:');b=s.index('.Lbody:',a)
s=s[:a]+(W/'spi_ring_video.inc').read_text()+s[b:]
# Pose preparation shares po_lines with scanout. Clear it after user time
# ends, inside the existing 1225-clock porch, so interrupted preparation
# cannot display compressed descriptors in the untouched side margins.
s=s.replace('WAIT r19,1321',"""ldi ZL,lo8(po_lines)
 ldi ZH,hi8(po_lines)
 lds r20,po_blue
 ldi r19,64
.Lclear_lines:
 .rept 7
 st Z+,r20
 .endr
 dec r19
 brne .Lclear_lines
 WAIT r19,133""")
at=s.index('.Ltop:')
s=s[:at]+""" lds r2,po_ring_palette
 sbi _SFR_IO_ADDR(PORTA),4
 cbi _SFR_IO_ADDR(PORTA),4
 ldi r20,3
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,15
 ldi r20,1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_ring_base+1
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 lds r20,po_ring_base
 out _SFR_IO_ADDR(SPDR),r20
 WAIT r19,16
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
"""+s[at:]
# Mac row addresses also affect the compressed SPI descriptor planes. With
# the complete tired pose, twelve padding bytes keep Sandman's resident data
# below its history-page boundary. Recheck this layout when changing blitters.
s=s.replace(' #include "PlayableMode/mac_rows.inc"',' .space 12,0\n #include "PlayableMode/mac_rows.inc"')
s+=(W/'playable_scene_video.inc').read_text()
(mode/'videoMode.s').write_text(s)
s=(R/'src/RealtimeDemo.c').read_text()
s=s.replace('uint16_t top[321]','uint8_t ring_scratch[620]')
s=s.replace('#include "wide_assets.h"','#include "PlayableStorage.h"\n#include "PlayableAudio.h"\n#include "PunchOutCore.h"\n#include "ring_assets.h"\nstatic PunchOutCore core;\nextern uint8_t po_palette[256];\nstatic const uint8_t po_floors[14] PROGMEM={216,216,216,40,40,40,40,160,160,160,160,160,160,186};\nvolatile uint16_t po_missed;\nvolatile uint8_t po_page,po_action,po_opp_action,po_phase,po_health,po_opp_health;')
s=s.replace('volatile int8_t po_x,po_y,po_mac_x,po_mac_y;','volatile int8_t po_x,po_mac_x,po_mac_y;volatile int16_t po_y;volatile uint8_t po_down;')
s=s.replace('po_commands[152][9]','po_commands[152][6]').replace('static uint8_t pose_rows[151*3];','volatile uint8_t po_epoch;')
a=s.index('static void prepare(void)');b=s.index('static void load_opponent(void)')
s=s[:a]+(W/'playable_runtime.inc').read_text()+s[b:]
s=s.replace('memcmp(sector,"PRB1",4)','memcmp(sector,"PFB1",4)').replace('memcmp(sector,"PRT2",4)','memcmp(sector,"PFA4",4)')
a=s.index('    po_sides=');b=s.index('    /* With zero rendered',a)
s=s[:a]+'''    PO_AudioInit(audio_base);PO_TableReset();if(!po_resume){PO_StartMatch(&core,po_opponent);SpiRamReadInto(0,32789,core.ram+0x42,2);}po_resume=0;po_scene=0;
    po_age=0;po_ticks=0;po_missed=0;po_page=1;po_pose=0;po_mac=0;
    po_x=0;po_y=0;po_mac_x=0;po_mac_y=0;po_mac_color=0;
    memset(po_lines,po_blue,sizeof(po_lines));if(po_fast_ready)ring_restore();else ring_init(ring_source,mac_source);po_fast_ready=0;po_scene_bank=0;hud();prepare();
'''+s[b:]
s=s.replace('dummy=dword(sector+24);','dummy=dword(sector+24);descriptor_base=dword(sector+32);audio_base=dword(sector+36);')
s=s.replace('SetRenderingParameters(16,0);po_enabled=0;po_loading=1;','PO_AudioStop();SetRenderingParameters(16,0);po_enabled=0;po_loading=1;')
s=s[:s.index('int main(void)')]+(W/'playable_main.inc').read_text()
# Both fight and scene packages use the same SD directory and transfer loop.
a=s.index('    FS_Select_Root(&fs)',s.index('static void load_opponent(void){'))
b=s.index('    if(memcmp(sector,"PFA4"',a)
s=s[:a]+'    po_down=po_resume && core.round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;\n    if(resident)SpiRamReadInto(0,32768,sector,512);else resource_open(po_opponent);\n'+s[b:]
a=s.index('    for(a=0;a<bytes;a+=512)',s.index('static void load_opponent(void){'))
b=s.index('    po_blue=',a)
s=s[:a]+'    if(!resident)resource_load(bytes,32768);\n'+s[b:]
s=s.replace('po_short=(sector[18]==56);','')
s=s.replace('uint8_t po_short,po_discard[8];','')
s=s.replace('uint8_t po_lines[448],po_commands[152][6],po_enabled,po_blue;', 'uint8_t po_lines[448],po_enabled,po_blue;extern uint8_t po_commands[152][6];')
s=s.replace('    if(!resident)resource_load(bytes,32768);','    for(uint16_t i=0;i<256;++i)po_palette[i]=sector[48+(i>>4)];\n    if(!resident)resource_load(bytes,32768);')
s=s.replace('static void load_opponent(void){','static void load_opponent(void){\n    uint8_t resident=resident_intro();')
s=s.replace('    if(!resident)resource_load(bytes,32768);','    uint32_t ring_source=dword(sector+40),mac_source=dword(sector+44);uint8_t mac_blocks=sector[20];\n    if(!resident)resource_load(bytes,32768);\n    if(!po_fast_ready){inflate_start(mac_source,0,0);po_anim=mac_source;while(mac_blocks--)inflate_block();}')
s=s.replace('static void load_opponent(void){',(W/'playable_scenes.inc').read_text().replace('/* RESIDENT_INFLATER */',(W/'resident_inflate.inc').read_text()+(W/'spi_ring_load.inc').read_text())+'\nstatic void load_opponent(void){',1)
(O/'Playable.c').write_text(s)
from build_playable_mac import build as build_mac
build_mac(R,O,mode)
flags=['-mmcu=atmega644','-DF_CPU=28636360UL','-Os','-std=gnu99','-fsigned-char','-ffreestanding','-fno-inline-small-functions','-fomit-frame-pointer','-mcall-prologues','-ffunction-sections','-fdata-sections','-flto','-DNO_EEPROM_FORMAT=1','-DPO_SPI_FIGHT_VM='+('0' if '--native-fight-vm' in sys.argv else '1'),'-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-DINTRO_LOGO=0','-DSOUND_MIXER=3','-DCUSTOM_MIXER_FILE="2a03_inline.s"','-DAUDIO_OUT_HSYNC_CYCLES=175','-DAUDIO_OUT_VSYNC_CYCLES=66','-DUART=0','-I'+str(O),'-I'+str(K),'-include',str(O/'PlayableStorage.h')]
# Assembly cannot include C declarations.
sources=[K/n for n in ('uzeboxVideoEngineCore.s','uzeboxCore.c','uzeboxSoundEngineCore.s','uzeboxVideoEngine.c','spiram.s')]
sources+=[K/'bootlib.s' if '--legacy-sd' in sys.argv else W/'PlayableBootlib.s']
sources+=[W/'PlayablePose.s',W/'PlayablePublish.s',W/'PlayableMacPublish.s',W/'PlayableHud.s']
sources+=list(O.glob('PunchOut*.c'))+[O/'Playable.c',O/'PlayableStorage.c',O/'PlayableAudio.c',O/'PlayableAudioControls.s']
objs=[]
for p in sources:
 obj=O/(p.stem+'.o');objs.append(str(obj));f=flags
 if p.suffix=='.s':f=flags[:-2]+['-x','assembler-with-cpp']
 run([tool('avr-gcc'),*f,'-c',str(p),'-o',str(obj)])
run([tool('avr-gcc'),*flags,'-Wl,--defsym=po_window=po_lines+265,--defsym=po_palette=0x800100,--defsym=po_commands=0x800200,-Tdata=0x800590,--gc-sections,-Map='+str(O/'Playable.map'),*objs,'-o',str(O/'Playable.elf')])
# Linked symbols provide the shared Mac row addresses below.
nm=subprocess.check_output([tool('avr-nm'),'-n',str(O/'Playable.elf')],text=True)
row_symbols={line.split()[-1]:int(line.split()[0],16) for line in nm.splitlines() if line.split() and re.match(r'^[0-9a-fA-F]+$',line.split()[0])}
run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(O/'Playable.elf'),str(O/'Playable.bin')])
size=subprocess.check_output([tool('avr-size'),'-A',str(O/'Playable.elf')],text=True);print(size)
sections={l.split()[0]:int(l.split()[1]) for l in size.splitlines() if l.startswith('.')}
flash=sections.get('.text',0)+sections.get('.data',0);ram=1168+sum(sections.get(n,0) for n in ('.data','.bss','.noinit'))
(O/'budget.json').write_text(json.dumps(dict(flash=flash,ram=ram,flash_free=61440-flash,ram_before_stack=4096-ram),indent=2))
(O/'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'),'-n','-S',str(O/'Playable.elf')],text=True))
symbols={line.split()[-1]:int(line.split()[0],16) for line in (O/'symbols.txt').read_text().splitlines() if line.split() and re.match(r'^[0-9a-fA-F]+$',line.split()[0])}
assert symbols['po_palette']==0x800100 and symbols['po_commands']==0x800200
assert symbols['__data_start']==0x800590 and symbols['__heap_start']<=0x801100

assert flash<=61440 and ram<3900,(flash,ram)
# Reject timing regressions before publishing the distribution cartridge.
run([sys.executable,'-B',str(R/'tools/test_playable_mixer_cycles.py')])
run([sys.executable,'-B',str(R/'tools/test_playable_publish_cycles.py')])
run([sys.executable,'-B',str(R/'tools/test_audio_controls_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_scanline_scratch.py')])
run([sys.executable,'-B',str(R/'tools/test_uniform_pixels.py')])
run([sys.executable,'-B',str(R/'tools/test_pose_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_publish_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_audio_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_inflate_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_table_address_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_table_word_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_pattern_class_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_fade_assembly.py')])
run([sys.executable,'-B',str(R/'tools/test_referee_scanline_clear.py')])
run([sys.executable,'-B',str(R/'tools/test_honda_pose_coverage.py')])
run([sys.executable,'-B',str(R/'tools/test_star_sound_once.py')])
run([sys.executable,'-B',str(R/'tools/test_direct_render_state.py')])
# Linked row code stays in flash; its pose descriptors live with each fight.
from resident_lz import pack as pack_mac,unpack as unpack_mac
metadata=json.loads((O/'mac-animation.json').read_text())['poses']
mac=bytearray(len(metadata)*4)
row_data=json.loads((O/'mac-descriptors.json').read_text())
addresses=[row_symbols['po_mac_row_'+str(row)]//2 for row,x in row_data]
mac+=bytes(v&255 for v in addresses)+bytes(v>>8 for v in addresses)+bytes(x for row,x in row_data)
for i,m in enumerate(metadata):struct.pack_into('<HBB',mac,i*4,len(metadata)*4+m['start'],m['origin'],m['height'])
assert len(mac)<=12288
from build_playable_effects import build as build_effects
mac+=bytes(12288-len(mac));mac+=build_effects(R,O)
assert len(mac)<=24576
mac+=bytes(24576-len(mac))
audio=(O/'audio.bin').read_bytes();audio=audio[:struct.unpack_from('<H',audio,6)[0]]
# Only the fade prefix needs to remain resident with the fight.
from extract_playable_audio import encode
# Keep complete records through the fade so decoder offsets can relocate.
full=(O/'audio.bin').read_bytes();start=struct.unpack_from('<H',full,6)[0]
at=start;fields=0
while fields<48:
    duration,mask=struct.unpack_from('<BH',full,at);assert duration
    fields+=duration;at+=3+mask.bit_count()
audio+=full[start:at]+bytes(3)
mac+=audio[:8]+bytes(2)+audio[10:]+bytes(17)
mac+=bytes((-len(mac))%256);mac_blocks=len(mac)//256
packed_mac=pack_mac(bytes(mac),15);assert unpack_mac(packed_mac,len(mac))==mac
# Ring decoding temporarily writes 7168 bytes over this disposable source.
# Preserve that backing span even when changed row addresses compress better.
packed_mac+=packed_mac[-1:]*max(0,7168-len(packed_mac))
for i in range(14):
    path=O/f'PF{i:02}.DAT';pf=bytearray(path.read_bytes())
    # Store the compressed ring immediately before the disposable common source.
    ring_at=struct.unpack_from('<I',pf,40)[0]-32768
    pf=pf[:ring_at+struct.unpack_from('<H',pf,ring_at)[0]]
    assert 65536<=32768+len(pf) and len(packed_mac)>=7168
    struct.pack_into('<I',pf,44,32768+len(pf));pf[20]=mac_blocks;pf+=packed_mac
    # This sector tail is never interpreted. Extend the final byte so the
    # outer resident compressor can continue its last run without a new literal.
    pf+=pf[-1:]*((-len(pf))%512);assert len(pf)<=98304
    struct.pack_into('<I',pf,4,len(pf));path.write_bytes(pf)
asset_report=json.loads((O/'assets-report.json').read_text())
for i,item in enumerate(asset_report):
    item['spi_bytes']=(O/f'PF{i:02}.DAT').stat().st_size
    item['mac_referee_decoded_bytes']=len(mac)
    item['mac_referee_compressed_bytes']=len(packed_mac)
(O/'assets-report.json').write_text(json.dumps(asset_report,indent=2))
run([sys.executable,'-B',str(R/'tools/test_resident_knockdowns.py')])
run([sys.executable,'-B',str(R/'tools/test_knockdown_selector_coverage.py')])
run([sys.executable,'-B',str(R/'tools/test_spi_ring_assets.py')])
run([sys.executable,'-B',str(R/'tools/test_playable_crowd_tables.py')])
run([sys.executable,'-B',str(R/'tools/test_spi_ring_pixels.py')])
from build_resident_intros import build as build_intros
build_intros()
from build_knockdown_assets import build as build_knockdowns
build_knockdowns()
from build_opening_scene import build as build_opening
build_opening()

data=(O/'Playable.bin').read_bytes();h=bytearray(512);h[:7]=b'UZEBOX\x01';h[409]=2
struct.pack_into('<IH',h,8,len(data),2026);title=b'PunchOut Playable Build';h[14:14+len(title)]=title;struct.pack_into('<I',h,334,zlib.crc32(data))
directory=bytearray(512);directory[:4]=b'PFB1';directory[4]=14;directory[5]=len(json.loads((O/"scenes.json").read_text()));payload=bytearray()
for i in range(14):
 b=(O/f'PF{i:02}.DAT').read_bytes();struct.pack_into('<HH',directory,8+i*4,122+len(payload)//512,len(b)//512);payload+=b
for i in range(directory[5]):
 b=(O/f'SC{i}.DAT').read_bytes();struct.pack_into('<HH',directory,8+(14+i)*4,122+len(payload)//512,len(b)//512);payload+=b
assert directory[5]==82 # Knockdown overlays occupy resource IDs 96..109.
directory[6]=14
for i in range(14):
 b=(O/f'KD{i:02}.DAT').read_bytes();struct.pack_into('<HH',directory,8+(96+i)*4,122+len(payload)//512,len(b)//512);payload+=b
directory[7]=4
for card in json.loads((O/'title-bouts.json').read_text())+[json.loads((O/'opening.json').read_text())]:
 i=card['resource'];b=(O/f'SC{i-14}.DAT').read_bytes()
 struct.pack_into('<HH',directory,8+i*4,122+len(payload)//512,len(b)//512);payload+=b
(O/'PUNCHOUT.UZE').write_bytes(h+data+bytes(61440-len(data))+directory+payload)
run([sys.executable,'-B',str(R/'tools/test_opening_scene.py')])
print('PLAYABLE',flash,ram,flush=True)

# Keep the 128-KiB base reproducible for comparison and future RAM reductions.
# The shipping build currently uses four 64-KiB banks for live crowd overlap.
if '--128k' not in sys.argv:
 run([sys.executable,'-B',str(R/'tools/build_match_initializers.py'),'--no-crowd-refresh'])
 run([sys.executable,'-B',str(R/'tools/build_crowd_playable.py'),'--stage-training','--rebuild-crowd'])



