"""Compare the shipping full-evasion uppercut art with original-ROM tile writes."""
import ast,hashlib,json,re,subprocess
from pathlib import Path
from avr_tools import host_compiler
from PIL import Image,ImageDraw
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from nes_fight_reference import NesFight,capture

R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime';B=R/'build/uppercut-art'
B.mkdir(parents=True,exist_ok=True)
# Reuse only the assembly-row decoder; the block test has its own entry point.
tree=ast.parse((R/'tools/test_block_art.py').read_text())
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('row_functions','assets')],type_ignores=[]),'rows','exec'))
meta,descriptors,render=assets(O)
header=(O/'assets.h').read_text();base=int(re.search(r'PO_MAC_STAR_MISS_BASE (\d+)',header)[1])
assert base==99 and len(meta)==base+38
source=(R/'src/playable_runtime.inc').read_text()
tables='\n'.join(re.findall(r'static const (?:u?int8_t) po_mac_star\w*\[\] PROGMEM=\{.*?\};',source,re.S))
body=source[source.index('    case PO_MAC_STAR_PUNCH:'):source.index('    case PO_MAC_HITSTUN:')]
assert body in (O/'Playable.c').read_text(),'Stale shipping selector'
fixture='''#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#define PROGMEM
#define pgm_read_byte(p) (*(const uint8_t *)(p))
#define PO_MAC_STAR_MISS_BASE 99
#define PO_MAC_STAR_PUNCH 1
TABLES
static struct {uint8_t mac_action_timer;struct {uint8_t punch_connected;} mac_vm;} core;
static const uint8_t original[]={
 [0 ... 3]=25,[4 ... 11]=85,[12 ... 15]=86,[16 ... 30]=85,
 [31]=87,[32]=88,[33 ... 34]=89,[35 ... 37]=90,[38 ... 43]=91,
 [44 ... 62]=92,[63 ... 65]=8,[66 ... 67]=9,[68]=93,[69]=94,[70 ... 77]=82};
int main(void){
 for(int consumed=0;consumed<=3;consumed++)for(int t=0;t<=(consumed==2?37:77);t++){
  uint8_t po_mac=0;int8_t po_mac_x=0;core.mac_action_timer=t;core.mac_vm.punch_connected=consumed;
  switch(PO_MAC_STAR_PUNCH){BODY}
  if(consumed==2)printf("%d %d %d\\n",t,po_mac,po_mac_x);
  else assert(po_mac==original[77-t] && po_mac_x==0);
 }
}'''.replace('TABLES',tables).replace('BODY',body)
test=B/'art-selector.c';test.write_text(fixture)
subprocess.run([host_compiler(),'-std=c99','-O2',str(test),'-o',str(test.with_suffix('.exe'))],check=True)
selected={int(t):(int(p),int(x)) for t,p,x in (line.split() for line in subprocess.check_output([str(test.with_suffix('.exe'))],text=True).splitlines())}
rom=read_ines(R/'assets/punchout.nes');palette=read_fight_profiles(rom.prg)[0].masked
samples=[];checked=0
for match,budget in ((0,0),(1,1)):
 entry=bytearray(capture(match)['handoff_ram']);entry[0x342]=3;entry[0x348]=budget
 native=NesFight(match,entry);bg=extract_background(rom.prg)
 for tick in range(1,83):
  ram=native.frame(16 if tick<=2 else 0);bg,high=mac_background(rom,bg,ram[0x61])
  if tick<45:continue
  index,dx=selected[82-tick]
  assert dx==176-ram[0x15],(match,tick,'horizontal return')
  _,pixels,_=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)
  expected=bytearray([1])*(256*240)
  for y in range(81,224):
   for x in range(60,216):
    value=pixels[y][x]
    if value and palette[value]!=palette[0]:expected[y*256+x]=rgb_to_uzebox332(NES_RGB[palette[value]])
  actual=render(index)
  assert actual==expected,(match,tick,'pixel mismatch',index)
  checked+=1
  if match==0 and tick in (45,46,58,62,65,67,68,69,70,74):samples.append((tick,dx,actual))
assert (O/'PlayableMode/mac_rows.inc').read_text()==(R/'default/playable/PlayableMode/mac_rows.inc').read_text()
canvas=Image.new('RGB',(len(samples)*100,200),(20,80,160));draw=ImageDraw.Draw(canvas)
for i,(tick,dx,raw) in enumerate(samples):
 for y in range(90,218):
  for x in range(70,160):
   c=raw[y*256+x]
   if c!=1:canvas.putpixel((i*100+x-70+dx,y-70),((c&7)*255//7,((c>>3)&7)*255//7,(c>>6)*85))
 draw.text((i*100+4,170),f'{tick}: x{dx:+}',fill='white')
canvas.save(B/'return-sequence.png')
report=dict(passed=True,native_art_updates=checked,opponents=2,selector_entries_checked=272,
 pixel_rows_added=0,descriptor_bytes_added=38*4,common_bytes=len(meta)*4+len(descriptors)*3,
 partial_tile_writes_preserved=True,horizontal_movement_verified=True,
 scope='Logical-frame original ROM poses and tile composition, not cycle-exact NES scanout.',
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
 cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
assert report['common_bytes']<=12288
(O/'uppercut-art-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
