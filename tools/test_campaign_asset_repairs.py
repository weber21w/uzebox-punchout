"""Validate refill initialization, native victory feet and music continuity."""
import argparse,hashlib,json,struct,pickle,zlib
from pathlib import Path
from capture_bout_intros import capture
from probe_128k_round_buffers import resource
from repair_campaign_assets import victory_descriptors
from pose_avr_test_cpu import load,run
from extract_chr_graphics import read_ines
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332

ROOT=Path(__file__).resolve().parents[1]
def decode(image,base,count):
 at=10;state=bytearray(14);result=[];jumps=0
 while len(result)<count:
  duration,mask=struct.unpack_from('<BH',image,base+at);at+=3
  if not duration:
   assert mask
   if mask>>8:base=24576;at=mask;jumps+=1
   else:at=10
   continue
  for i in range(14):
   if mask>>i&1:state[i]=image[base+at];at+=1
  result.extend([bytes(state)]*duration)
 return result[:count],jumps
def initial_digits(image):
 at=41472+struct.unpack_from('<H',image,41472+32)[0];initial=bytearray(1172)
 while True:
  target,n=struct.unpack_from('<HB',image,at);at+=3
  if target==65535:break
  initial[target:target+n]=image[at:at+n];at+=n
 return initial[0x12d:0x131]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);a=p.parse_args();base=a.base.resolve()
 cart=(base/'PUNCHOUT.UZE').read_bytes();program,s=load(base/'Playable.elf');refills=[]
 for m in range(14):
  expected=capture(m)['handoff_ram'][0x32d:0x331];assert initial_digits(resource(cart,m))==expected,m
  refills.append(dict(match=m,digits=list(expected)))
 poses=json.loads((ROOT/'default/training-runtime/mac-animation.json').read_text())['poses']
 rows=victory_descriptors(json.loads((ROOT/'default/training-runtime/mac-descriptors.json').read_text()),poses)
 rom=read_ines(ROOT/'assets/punchout.nes');bg=extract_background(rom.prg);palette=read_fight_profiles(rom.prg)[0].masked;checked=0
 for pose in (79,80,81,80,81):
  info=poses[pose]
  for value in info['pose']:bg,high=mac_background(rom,bg,value)
  pixels=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)[1]
  for y in range(info['origin'],info['origin']+info['height']):
   row,x=rows[info['start']+y-info['origin']];mem=bytearray([1])*65536
   _,cycles,_,writes,_=run(program,s['po_mac_row_'+str(row)],mem,0,0,0,0,registers={16:0,17:114,18:255,19:183,20:23,28:0,29:8})
   actual=bytearray([1])*240
   for dest in writes:actual[x+24+dest-0x800]=mem[dest]
   expected=bytes(rgb_to_uzebox332(NES_RGB[palette[pixels[y][v]]]) if pixels[y][v] and palette[pixels[y][v]]!=palette[0] else 1 for v in range(240))
   assert bytes(actual)==expected,(pose,y);assert cycles==77;checked+=1
 music=[]
 for index in (*range(53,81),*range(82,96)):
  raw=resource(cart,index);offset=0 if index>=82 else struct.unpack_from('<H',raw,288)[0]*512
  movie=raw[offset:];match=index-82 if index>=82 else (index-53)%14;rn=1 if index>=82 else 2+(index>=67)
  if rn==1:data=capture(match)
  else:data=pickle.loads(zlib.decompress((ROOT/f'build/complete-round-returns/m{match:02}-r{rn}.bin').read_bytes()))
  trigger=[t for t,song in data['events'] if song==31][-1];age=data['duration']-trigger-1;first=data['frames'][0][0]
  handoff=struct.unpack_from('<H',movie,26)[0];image=movie[1024:132096];audio=struct.unpack_from('<I',movie,12)[0]
  assert initial_digits(image)==bytes(refills[match]['digits']),(match,rn,'Cached refill digits')
  frames,jumps=decode(image,audio,handoff+1200);canonical,_=decode(image,24576,age+1200)
  assert frames[:handoff]==data['audio'][first:],(match,rn,'Entrance controls')
  assert frames[handoff:]==canonical[age:],(match,rn,'Music restarted or skipped')
  assert jumps==1
  music.append(dict(match=match,round=rn,handoff=handoff,resume_music_field=age,continuation_fields=1200))
 report=dict(passed=True,refill_profiles=refills,movie_refill_cases=42,native_victory_rows=checked,victory_row_cycles=77,music_cases=music,
  source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
   (Path(__file__),ROOT/'tools/repair_campaign_assets.py')},
  cartridge_sha256=hashlib.sha256(cart).hexdigest(),elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest())
 (base/'asset-repair-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Passed14 native refill profiles,',checked,'native victory rows and42 music continuations')
if __name__=='__main__':main()
