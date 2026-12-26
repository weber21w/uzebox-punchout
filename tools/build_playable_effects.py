"""Original multichannel effects and referee art, expanded into low SPI RAM at bout load."""
import struct,json
from extract_playable_audio import Memory
from mini6502 import CPU
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332

def build(root,out):
 blob=bytearray(46*4);report=[];streams={}
 for channel,limit in ((0,24),(1,21)):
  for effect in range(1,limit+1):
   m=Memory();cpu=CPU(m);m[0xf0+channel]=effect;states=[]
   for frame in range(255):
    cpu.pc=0x8000;cpu.depth=0
    for _ in range(10000):
     if not cpu.step():break
    else:raise ValueError('SFX driver timeout')
    states.append(m.apu.state());m.apu.finish_field()
    if not m[0xf4+channel]:break
   else:raise ValueError(('SFX did not finish',channel,effect))
   slot=effect+channel*24
   # Channel ownership is part of the effect: bell uses both pulses,
   # dodge/miss/block use noise, and two effects also use triangle.
   mask=(1<<channel)|sum(1<<ch for ch,amp in enumerate((2,6,10,13)) if ch!=channel and any(s[amp] for s in states))
   assert channel==0 or not mask&~6 # second request owns pulse 2/triangle only
   start=len(blob)
   struct.pack_into('<HBB',blob,slot*4,start,len(states),mask)
   previous=bytes(14)
   for state in states:
    for ch,(a,b) in enumerate(((0,4),(4,8),(8,11),(11,14))):
     if mask>>ch&1:blob+=bytes((state[j]-previous[j])&255 for j in range(a,b))
    previous=state
   stream=bytes(blob[start:])
   if stream in streams:
    del blob[start:]
    struct.pack_into('<H',blob,slot*4,streams[stream])
   else:streams[stream]=start
   report.append(dict(channel=channel,effect=effect,frames=len(states),mask=mask))
 assert len(blob)<=19024-12288
 blob+=bytes(19024-12288-len(blob))
 rom=read_ines(root/'assets/punchout.nes');base=extract_background(rom.prg)
 palette=read_fight_profiles(rom.prg)[0].masked
 colors={0:12,255:13,183:14,23:15}
 for bubble in (169,168):
  bg=base
  for pose in (149,174,165,bubble):bg,high=mac_background(rom,bg,pose)
  _,pixels,_=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)
  for y in range(136,184):
   row=[]
   for x in range(164,228):
    v=pixels[y][x]
    c=rgb_to_uzebox332(NES_RGB[palette[v]])
    if c==114:c=255
    row.append(colors[c] if v and palette[v]!=palette[0] else 0)
   blob+=bytes((row[x]<<4)|row[x+1] for x in range(0,64,2))
 # Original GET UP! tile update ($3A), in previously unused resident space.
 assert len(blob)==22096-12288
 bg,high=mac_background(rom,base,58)
 # Tile-only update: retain the count screen CHR bank (pose default is wrong).
 _,pixels,_=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,0)
 for y in range(216,224):
  row=[13 if pixels[y][x] and palette[pixels[y][x]]!=palette[0] else 0 for x in range(88,152)]
  blob+=bytes((row[x]<<4)|row[x+1] for x in range(0,64,2))
 # Decode the ROM DMC crowd, low-pass and resample for the 1/8-HSYNC PCM slot.
 samples=[];level=64
 for byte in rom.prg[0x1e000:0x1ec01]:
  for bit in range(8):
   if byte>>bit&1:
    if level<=125:level+=2
   elif level>=2:level-=2
   samples.append(level)
 # Fixed-length periodic buffer (~0.75 seconds); average before decimation.
 pcm=[]
 for i in range(1472):
  a=i*len(samples)//1472;b=(i+1)*len(samples)//1472
  pcm.append(round(sum(samples[a:b])/(b-a)))
 mean=sum(pcm)/len(pcm)
 pcm=bytes(max(-31,min(31,round((v-mean)*0.8)))&255 for v in pcm)
 packed=bytes((min(15,max(0,round(((pcm[i] if pcm[i]<128 else pcm[i]-256)/4)+8)))<<4)|min(15,max(0,round(((pcm[i+1] if pcm[i+1]<128 else pcm[i+1]-256)/4)+8))) for i in range(0,len(pcm),2))
 blob+=bytes(23024-12288-len(blob));blob+=packed
 (out/'crowd-pcm.bin').write_bytes(pcm)
 (out/'effects-report.json').write_text(json.dumps(report,indent=2))
 (out/'effects.bin').write_bytes(blob)
 return blob
