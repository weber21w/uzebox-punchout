"""Verify recoil timing, composed pixels, and all shared Mac SPI descriptors."""
import hashlib,json,re,struct,subprocess
from pathlib import Path
from avr_tools import host_compiler
from resident_lz import unpack
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332

R=Path(__file__).resolve().parents[1];P=R/'default/playable';O=R/'default/training-runtime'
cache=R/'build/block-recoil-assets'
def row_functions(path):
 code=[];labels={}
 for line in path.read_text().splitlines():
  line=line.strip()
  if not line or line.startswith('.'):continue
  if line.endswith(':'):labels[line[:-1]]=len(code)
  else:code.append(line)
 colors={16:0,17:114,18:255,19:183,20:23};rows={}
 for name,start in labels.items():
  if not name.startswith('po_mac_row_'):continue
  pixels=bytearray([1])*32;stack=[];pc=start
  for _ in range(300):
   instruction=code[pc];pc+=1;op=instruction.split()[0]
   if op=='std':
    offset,register=map(int,re.fullmatch(r'std Y\+(\d+),r(\d+)',instruction).groups());pixels[offset]=colors[register]
   elif op in ('rcall','call'):stack.append(pc);pc=labels[instruction.split()[1]]
   elif op in ('rjmp','jmp'):pc=labels[instruction.split()[1]]
   elif op=='ret':
    if not stack:break
    pc=stack.pop()
   else:assert op=='nop',instruction
  else:raise AssertionError(('Unterminated Mac row',name))
  rows[int(name.removeprefix('po_mac_row_'))]=bytes(pixels)
 return rows
def assets(folder):
 meta=json.loads((folder/'mac-animation.json').read_text())['poses']
 descriptors=json.loads((folder/'mac-descriptors.json').read_text())
 pixels=row_functions(folder/'PlayableMode/mac_rows.inc')
 def render(index):
  image=bytearray([1])*(256*240);m=meta[index]
  for y in range(m['height']):
   row,x=descriptors[m['start']+y];at=(m['origin']+y)*256+x+24
   image[at:at+32]=pixels[row]
  return bytes(image)
 return meta,descriptors,render
old_meta,old_rows,old_render=assets(P);meta,rows,render=assets(cache)
block_index=len(old_meta)
assert len(meta)>block_index and meta[block_index]['pose']==[94,5]
for index in range(len(old_meta)):assert render(index)==old_render(index),('Changed prior Mac pose',index)
rom=read_ines(R/'assets/punchout.nes');bg=extract_background(rom.prg)
for pose in (94,5):bg,high=mac_background(rom,bg,pose)
_,native,_=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)
palette=read_fight_profiles(rom.prg)[0].masked;expected=bytearray([1])*(256*240)
for y in range(81,224):
 for x in range(60,216):
  value=native[y][x]
  if value and palette[value]!=palette[0]:expected[y*256+x]=rgb_to_uzebox332(NES_RGB[palette[value]])
assert render(block_index)==expected,'Composed recoil differs from original tile writes'
assert (P/'PlayableMode/mac_rows.inc').read_text()==(cache/'PlayableMode/mac_rows.inc').read_text(),'Recoil added pixel-row code'
# Compile the cartridge's actual recoil pose selector, including its request
# frame, six-frame first pose, four-frame return and paired wait.
source=(R/'src/playable_runtime.inc').read_text();body=source[source.index('    case PO_MAC_HITSTUN:'):source.index('    case PO_MAC_KNOCKDOWN:')]
shipping=(O/'Playable.c').read_text()
assert shipping[shipping.index('    case PO_MAC_HITSTUN:'):shipping.index('    case PO_MAC_KNOCKDOWN:')]==body,'Stale shipping recoil selector'
assert f'#define PO_MAC_BLOCK_RETURN {block_index}' in (O/'assets.h').read_text(),'Stale shipping recoil index'
fixture=r'''
#include <assert.h>
#include "PunchOutCore.h"
#define PO_MAC_BLOCK_RETURN 98
static struct {unsigned char mac_action_timer,script;} core;
static unsigned char PO_RamRead8Stub(void *p,int a){return core.script;}
#define PO_RamRead8 PO_RamRead8Stub
int main(void){
 for(int t=11;t>=0;t--){
  core.mac_action_timer=t;core.script=t==11?0x88:8;
  unsigned char po_mac=0,previous_mac=83;
  switch(PO_MAC_HITSTUN){BODY}
  assert(po_mac==(t==11?83:t>4?84:98));
 }
 return 0;
}'''.replace('BODY',body)
test=R/'build/block-art-prototype/selector.c';test.write_text(fixture)
subprocess.run([host_compiler(),'-std=c99','-O2','-I'+str(P/'host-test'),'-I'+str(R/'src'),str(test),'-o',str(test.with_suffix('.exe'))],check=True)
subprocess.run([str(test.with_suffix('.exe'))],check=True)
def decode_common(path):
 pf=path.read_bytes();at=struct.unpack_from('<I',pf,44)[0]-32768;size=pf[20]*256
 try:return unpack(pf[at:],size)
 except AssertionError as error:
  produced,wanted,used,total=error.args[0];assert produced==wanted==size
  return unpack(pf[at:at+used],size)
symbols={line.split()[-1]:int(line.split()[0],16) for line in (O/'symbols.txt').read_text().splitlines() if len(line.split()) in (3,4)}
addresses=[symbols['po_mac_row_'+str(row)]//2 for row,x in rows]
prefix=bytearray(len(meta)*4)+bytes(v&255 for v in addresses)+bytes(v>>8 for v in addresses)+bytes(x for row,x in rows)
for i,m in enumerate(meta):struct.pack_into('<HBB',prefix,i*4,len(meta)*4+m['start'],m['origin'],m['height'])
assert len(prefix)<=12288;prefix+=bytes(12288-len(prefix))
for match in range(14):
 common=decode_common(O/f'PF{match:02}.DAT');previous=decode_common(P/f'PF{match:02}.DAT')
 assert common[:12288]==prefix,('Stale shipping Mac descriptors',match)
 assert common[12288:24576]==previous[12288:24576],('Changed effects/PCM',match)
 if json.loads((O/'budget.json').read_text()).get('complete_results'):
  # The completed result flow adds a resident loss prefix. Decode every
  # resident track rather than requiring the obsolete audio blob verbatim.
  audio=common[24576:]
  for slot,song in enumerate((31,29,30,6,7)):
   at=struct.unpack_from('<H',audio,slot*2)[0];states=bytearray();state=bytearray(14)
   while True:
    duration,mask=struct.unpack_from('<BH',audio,at);at+=3
    if not duration:break
    for ch in range(14):
     if mask>>ch&1:state[ch]=audio[at];at+=1
    states+=state*duration
   native=(P/f'audio-{song}.raw').read_bytes()
   assert states==native[:len(states)],(match,slot,'changed resident music')
   assert len(states)==len(native) if slot<3 else len(states)>=48*14
 else:assert common[24576:]==previous[24576:],('Changed audio',match)
report=dict(passed=True,existing_poses_preserved=len(old_meta),composed_return_pose=block_index,
 original_composed_pixels=True,pixel_row_code_bytes_added=0,selector_timing=True,
 fight_packages_checked=14,effects_and_pcm_unchanged=True,resident_music_matches_original=True,
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'block-art-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
