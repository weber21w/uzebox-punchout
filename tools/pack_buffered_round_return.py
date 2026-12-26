"""Build and replay-check isolated later-round entrance buffers.

The captured HUD is reference-only until a live HUD overlay is implemented.
No release resources are modified. Buffered output needs a new decoder and 200-line scanout.
"""
import argparse,json,pickle,zlib,struct,hashlib
from pathlib import Path
from build_bout_intros import changes
from extract_playable_audio import encode

def build(source,destination,buffered=False,gap=3):
 d=pickle.loads(zlib.decompress(source.read_bytes()));mapping={};palette=[None]*256
 previous_used=set();buffers=[None,None];front=0;palette_peak=0
 events=[];frames=[];old_palette=bytes(768);old_pixels=None;first=d['frames'][0][0]
 for time,raw in d['frames'][:-1]:
  # Same 200-line crop as the production resident intro.
  raw=raw[20*240:44*240]+raw[48*240:224*240]+(b'' if buffered else bytes(32*240))
  triples=[raw[a:a+3] for a in range(0,len(raw),3)];used=set(triples);assert len(used)<=256
  protected=used|previous_used if buffered else used
  palette_peak=max(palette_peak,len(protected));assert len(protected)<=256
  for t in sorted(used):
   if t in mapping:continue
   slot=next(i for i,v in enumerate(palette) if v not in protected)
   if palette[slot] is not None:del mapping[palette[slot]]
   palette[slot]=t;mapping[t]=slot
  rgb=bytes(palette[i][c] if palette[i] else 0 for c in range(3) for i in range(256));pixels=bytes(mapping[t] for t in triples)
  if old_pixels is None:
   base=bytearray(512)+rgb+pixels+(pixels if buffered else b'');initial=bytes(base);buffers=[pixels,pixels]
  else:
   events.append(time-first)
   events.extend((0x8000+a,bytes(p)) for a,p in changes(old_palette,rgb))
   back=1-front if buffered else 0
   events.extend(((a+(0x4000 if back else 0)) if buffered else 1280+a,bytes(p)) for a,p in changes(buffers[back] if buffered else old_pixels,pixels,gap=gap))
   events.append((65531 if buffered else 65535,None))
   buffers[back]=pixels;front=back
  frames.append((time-first,raw));old_palette=rgb;old_pixels=pixels;previous_used=used
 events.extend((d['duration']-first,(65534,None)))
 base+=bytes((-len(base))%512);audio=len(base)
 base+=struct.pack('<5H',10,0,0,0,0)+encode(d['audio'][first:],None)+bytes(17)
 pool=bytearray();offsets={}
 for payload in sorted({p for e in events if isinstance(e,tuple) for p in [e[1]] if p is not None},key=lambda p:(-len(p),p)):
  at=pool.find(payload)
  if at<0:at=len(pool);pool+=payload
  offsets[payload]=at
 pool_base=len(base);base+=pool;stream=len(base);assert stream<65536
 commands=bytearray()
 for event in events:
  if isinstance(event,int):commands+=struct.pack('<H',event);continue
  dst,p=event;commands+=struct.pack('<H',dst)
  if p is not None:commands+=struct.pack('<BH',len(p),pool_base+offsets[p])
 base+=commands+bytes(256);base+=bytes((-len(base))%512);assert len(base)<=262144 if buffered else len(base)<=131072
 base[:4]=b'PSC2';struct.pack_into('<I',base,4,len(base));struct.pack_into('<HBB',base,8,audio,1,0)
 struct.pack_into('<H',base,256,stream);base[260:264]=b'DBR1' if buffered else b'RAW1'
 framebuffer=bytearray(initial[1280:]);front=0;pal=bytearray(initial[512:1280]);at=0
 checked=0
 for i,(time,raw) in enumerate(frames):
  if i:
   due=struct.unpack_from('<H',commands,at)[0];at+=2;assert due==time
   while True:
    dst=struct.unpack_from('<H',commands,at)[0];at+=2
    if dst in (65531,65535):
     if dst==65531:front=1-front
     break
    n,offset=struct.unpack_from('<BH',commands,at);at+=3;p=base[offset:offset+n]
    if dst&32768:
     start=dst&32767
     if buffered:
      visible=set(framebuffer[front*16000:(front+1)*16000])
      assert all((start+j)%256 not in visible or pal[start+j]==value for j,value in enumerate(p)),(time,dst,'visible palette write')
     pal[start:start+n]=p
    else:
     offset=(dst&0x3fff)+(16000 if dst&0x4000 else 0) if buffered else dst-1280
     if buffered:
      assert offset>=0 and offset+n<=32000
      assert offset+n<=front*16000 or offset>=(front+1)*16000,(time,dst,'visible pixel write')
     framebuffer[offset:offset+n]=p
    if buffered:checked+=1
  assert bytes(pal[c*256+v] for v in (framebuffer[front*16000:(front+1)*16000] if buffered else framebuffer) for c in range(3))==raw,(d['round'],time)
 assert struct.unpack_from('<HH',commands,at)==(d['duration']-first,65534)
 if buffered:
  from resident_lz import pack,unpack
  compressed=pack(bytes(commands),w=13)
  assert unpack(compressed,len(commands))==bytes(commands)
  # Sizing only: reserve an 8-KiB decoder history and 256-byte lookahead.
  compressed_spi=((stream+len(compressed)+256+511)//512)*512+8192
 else:compressed=b'';compressed_spi=0
 destination.write_bytes(base)
 report=dict(passed=True,match=d['match'],round=d['round'],bytes=len(base),frames=len(frames),duration=d['duration']-first,
  clock_start=d['clock_start']-first,decoder='buffered prototype, requires runtime support' if buffered else 'existing RAW1',display_lines=200,extra_resource_ids=0,
  compressed_command_bytes=len(compressed),compressed_spi_estimate=compressed_spi,compressed_decoder_integrated=False,span_gap=gap,buffered=buffered,protected_patch_checks=checked,spi_bytes=len(base),fits_128k=len(base)<=131072,palette_peak=palette_peak,commands_bytes=len(commands),dictionary_bytes=len(pool),audio_bytes=pool_base-audio,
  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),scope=__doc__.strip(),ready_for_release=False)
 destination.with_suffix('.json').write_text(json.dumps(report,indent=2));return report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('destination',type=Path)
 p.add_argument('--buffered',action='store_true');p.add_argument('--gap',type=int,default=3)
 a=p.parse_args();print(json.dumps(build(a.source,a.destination,a.buffered,a.gap),indent=2))

