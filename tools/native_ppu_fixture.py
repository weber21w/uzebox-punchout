"""Independent NES PPU fixtures using the original ROM's untouched CHR.

Only an intermediate test ROM's CPU setup and nametable/OAM payload are changed.
The emulator executes the PPU/MMC2. This is not execution of gameplay/handoffs,
not a distributed ROM, and not the Uzebox renderer. Pixel output is NES colors.
"""
import hashlib,json,os,subprocess
from pathlib import Path
from extract_chr_graphics import read_ines

ROOT=Path(__file__).resolve().parents[1]
RECORD_BYTES=2341
PATH_FIX=r'''#define _GNU_SOURCE
#include <stdlib.h>
#include <string.h>
#include <errno.h>
/* The installed FCEUX2.5 wrapper supplies a buffer smaller than PATH_MAX to
 * glibc's fortified realpath. Resolve into an allocation, then check the
 * actual length before copying. This shim is local to the verifier process.
 */
char *__realpath_chk(const char *path,char *to,size_t size){
 char *value=realpath(path,0);if(!value)return 0;size_t n=strlen(value)+1;
 if(n>size){free(value);errno=ENAMETOOLONG;return 0;}
 memcpy(to,value,n);free(value);return to;
}
'''
SETUP=r'''.setcpu "6502"
.segment "CODE"
reset:
 sei
 cld
 ldx #$ff
 txs
 lda #0
 sta $2000
 sta $2001
 sta $4010
 sta $e0
 sta $e1
 lda #$40
 sta $4017
 bit $2002
first_vblank:
 bit $2002
 bpl first_vblank
second_vblank:
 bit $2002
 bpl second_vblank
 lda #0
 sta $a000
 sta $d000
 sta $f000
 lda #5
 sta $b000
 lda $8920
 sta $c000
 lda $8921
 sta $e000
 bit $2002
 lda #$20
 sta $2006
 lda #0
 sta $2006
 sta $00
 lda #$80
 sta $01
 ldx #8
 ldy #0
copy_nametables:
 lda ($00),y
 sta $2007
 iny
 bne copy_nametables
 inc $01
 dex
 bne copy_nametables
copy_oam:
 lda $8800,y
 sta $0200,y
 iny
 bne copy_oam
 lda #$3f
 sta $2006
 lda #0
 sta $2006
 ldy #0
copy_palette:
 lda $8900,y
 sta $2007
 iny
 cpy #32
 bne copy_palette
 lda #1
 sta $e0
loop:
 bit $2002
 bpl loop
 inc $e1
 lda #0
 sta $2003
 lda #2
 sta $4014
 bit $2002
 lda $8922
 sta $2000
 lda $8923
 sta $2005
 lda #0
 sta $2005
 lda $8924
 sta $2001
wait_vblank_end:
 bit $2002
 bmi wait_vblank_end
 jmp loop
interrupt:
 rti
.segment "VECTORS"
.word interrupt,reset,interrupt
'''


def run(fixtures,out,*,ppu_core=1,backend='mesen',original_split=False):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    original=(ROOT/'assets/punchout.nes').read_bytes();rom=read_ines(ROOT/'assets/punchout.nes')
    assert rom.mapper==9 and len(rom.prg)==131072 and len(rom.chr_rom)==131072
    (out/'pathfix.c').write_text(PATH_FIX)
    subprocess.run(['gcc','-O2','-fPIC','-shared',str(out/'pathfix.c'),'-o',str(out/'pathfix.so')],check=True)
    setup_source=SETUP
    if original_split:
        # Call the ROM's untouched fixed-bank sprite-zero routine. Only the
        # setup harness changes; bank13 and all CHR bytes remain original.
        setup_source=setup_source.replace(' sta $e1',' sta $e1\n sta $e2\n sta $12\n sta $22')
        setup_source=setup_source.replace(' lda $8922\n sta $2000',' lda $8925\n sta $15\n lda #1\n sta $16\n lda $8922\n sta $10\n sta $2000')
        setup_source=setup_source.replace(' lda $8924\n sta $2001',' lda $8924\n sta $11\n sta $2001')
        setup_source=setup_source.replace(' jmp loop\ninterrupt:',' jsr $a09a\n inc $e2\n jmp loop\ninterrupt:')
    (out/'setup.s').write_text(setup_source)
    (out/'setup.cfg').write_text('MEMORY { ROM: start=$E000,size=$2000,file=%O,fill=yes; }\nSEGMENTS { CODE: load=ROM,type=ro; VECTORS: load=ROM,type=ro,start=$FFFA; }\n')
    subprocess.run(['ca65',str(out/'setup.s'),'-o',str(out/'setup.o')],check=True)
    subprocess.run(['ld65','-C',str(out/'setup.cfg'),str(out/'setup.o'),'-o',str(out/'setup.bin')],check=True)
    setup=(out/'setup.bin').read_bytes();assert len(setup)==8192
    prg=bytearray(rom.prg);prg[-8192:]=setup
    assert prg[13*8192:14*8192]==rom.prg[13*8192:14*8192]
    test_rom=rom.header+prg+rom.chr_rom;path=out/'fixture.nes';path.write_bytes(test_rom)
    assert test_rom[-len(rom.chr_rom):]==original[-len(rom.chr_rom):]
    records=bytearray()
    for f in fixtures:
        assert len(f['ppu'])==2048 and len(f['oam'])==256 and len(f['palette'])==32 and f['height'] in (8,16)
        records+=f['ppu']+f['oam']+f['palette']+bytes((f['low_fe'],f['high_fe'],0x31 if f['height']==16 else 0x11,f['scroll'],f.get('mask',10)))
        if original_split:
            assert f.get('mask',10)&24==24
            records.append(f['bottom_scroll'])
    record_bytes=RECORD_BYTES+int(original_split)
    (out/'fixtures.bin').write_bytes(records);assert len(records)==len(fixtures)*record_bytes
    if backend=='mesen':
        core=ROOT/'build/native-mesen-core-v41/Libretro/mesen_libretro.so'
        assert core.is_file(),'Build the pinned Mesen Libretro core before running this verifier'
        runner=out/'mesen-runner'
        subprocess.run(['gcc','-O2','-Wall','-Wextra','-I'+str(core.parent),str(ROOT/'tools/native_mesen_frontend.c'),'-ldl','-o',str(runner)],check=True)
        with (out/'mesen.log').open('w') as log:
            subprocess.run([str(runner),str(core),str(path),str(out/'fixtures.bin'),str(out/'pixels.bin'),str(out),str(record_bytes)],
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=max(30,len(fixtures)*3))
        pixels=(out/'pixels.bin').read_bytes();assert len(pixels)==len(fixtures)*61440
        assert path.read_bytes()[-len(rom.chr_rom):]==rom.chr_rom
        state=(out/'states.bin').read_bytes();assert len(state)==len(fixtures)*6
        if original_split:
            assert all(state[i*6+2]>=2 for i in range(len(fixtures))),'Original sprite-zero routine did not return'
        (out/'execution.json').write_text(json.dumps(dict(original_sprite_zero_routine_executed=original_split,
            original_fixed_bank_13_unchanged=True,original_CHR_unchanged=True,
            original_routine_sha256=hashlib.sha256(rom.prg[13*8192+0x9a:13*8192+0xd1]).hexdigest(),
            original_whole_game_CPU_executed=False,record_bytes=record_bytes,fixtures=len(fixtures)),indent=2)+'\n')
        return [pixels[i*61440:(i+1)*61440] for i in range(len(fixtures))]
    assert backend=='fceux'
    assert not original_split,'Split fixtures require the independently verified Mesen core'
    # The setup ROM consumes each payload on reset. No Lua PPU reads occur
    # before capture, so observing the result cannot perturb MMC2 latches.
    lua='''emu.speedmode("nothrottle")
local f=assert(io.open(%s,"rb"));local payload=f:read("*all");f:close()
local pixels=assert(io.open(%s,"wb"));local states=assert(io.open(%s,"wb"))
for case=0,%d-1 do
 for i=0,%d-1 do rom.writebyte(16+i,string.byte(payload,case*%d+i+1)) end
 emu.poweron()
 for i=1,8 do emu.frameadvance() end
 assert(memory.readbyte(0xe0)==1 and memory.readbyte(0xe1)>=2,"fixture setup incomplete")
 for y=0,239 do
  local row={}
  for x=0,255 do local r,g,b,p=emu.getscreenpixel(x,y,true);row[x+1]=string.char(p) end
  pixels:write(table.concat(row))
 end
 states:write(string.char(memory.readbyte(0xe0),memory.readbyte(0xe1)))
end
pixels:close();states:close();emu.exit()
'''%(json.dumps(str(out/'fixtures.bin')),json.dumps(str(out/'pixels.bin')),json.dumps(str(out/'states.bin')),len(fixtures),RECORD_BYTES,RECORD_BYTES)
    (out/'run.lua').write_text(lua)
    for name in ('pixels.bin','states.bin'):
        path=out/name
        if path.exists():path.unlink()
    config=out/'config';config.mkdir(exist_ok=True)
    env=dict(os.environ,LD_PRELOAD=str(out/'pathfix.so'),QT_QPA_PLATFORM='offscreen',SDL_VIDEODRIVER='dummy',FCEUX_HOME=str(config))
    with (out/'fceux.log').open('w') as log:
        subprocess.run(['/usr/games/fceux','--no-config','1','--sound','0','--frameskip','0','--nospritelim','0','--newppu',str(ppu_core),
                        '--loadlua',str(out/'run.lua'),str(out/'fixture.nes')],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=max(30,len(fixtures)*3),check=True)
    pixels=(out/'pixels.bin').read_bytes();assert len(pixels)==len(fixtures)*61440
    for i in range(len(fixtures)):assert (out/'states.bin').read_bytes()[i*2]==1
    return [pixels[i*61440:(i+1)*61440] for i in range(len(fixtures))]
