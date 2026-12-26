"""Prototype ROM tile-writer catalog and normalized descriptor packing."""
import argparse,hashlib,json,re
from pathlib import Path
from extract_chr_graphics import read_ines
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from repair_campaign_assets import victory_descriptors
ROOT=Path(__file__).resolve().parents[1]
REGS={0:16,114:17,255:18,183:19,23:20}
def unpack_functions(path):
 lines=path.read_text().splitlines();blocks={};name=None
 for line in lines[lines.index('.section .text')+1:]:
  if not line.strip() or line.startswith('.'):continue
  if line.endswith(':'):name=line[:-1];blocks[name]=[]
  else:blocks[name].append(line)
 result=[]
 for i in range(1133):
  todo=['po_mac_row_'+str(i)];stores=[]
  while todo:
   for line in blocks[todo.pop()]:
    words=line.split()
    if words[0]=='std':stores.append(' std '+words[1])
    elif words[0] in ('call','rcall','jmp','rjmp') and not words[1].startswith(('po_local_','po_mac_delay_')):todo.append(words[1])
  result.append(tuple(sorted(stores)))
 return result

def pack(chains):
 chains=[(list(v),{i:0}) for i,v in enumerate(chains)]
 while True:
  found=False
  for a,(small,si) in enumerate(chains):
   for b,(large,li) in enumerate(chains):
    if a==b or len(small)>len(large):continue
    off=next((i for i in range(len(large)-len(small)+1) if large[i:i+len(small)]==small),None)
    if off is None:continue
    li.update({k:v+off for k,v in si.items()});chains.pop(a);found=True;break
   if found:break
  if not found:break
 while len(chains)>1:
  best=(0,None,None)
  for a,(left,_) in enumerate(chains):
   for b,(right,_) in enumerate(chains):
    if a==b:continue
    for n in range(min(len(left),len(right)),best[0],-1):
     if left[-n:]==right[:n]:best=(n,a,b);break
  n,a,b=best
  if not n:break
  left,li=chains[a];right,ri=chains[b];off=len(left)-n
  chains=[c for j,c in enumerate(chains) if j not in (a,b)]+[(left+right[n:],{**li,**{k:v+off for k,v in ri.items()}})]
 rows=[];starts={}
 for chain,indices in chains:
  starts.update({k:len(rows)+v for k,v in indices.items()});rows.extend(chain)
 return rows,starts

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'build/native-mac-catalog');p.add_argument('--defense-only',action='store_true');a=p.parse_args();out=a.out.resolve();out.mkdir(exist_ok=True)
 meta=json.loads((ROOT/'default/training-runtime/mac-animation.json').read_text())['poses'];meta=[dict(v) for v in meta]
 rows=victory_descriptors(json.loads((ROOT/'default/training-runtime/mac-descriptors.json').read_text()),meta)
 functions=unpack_functions(ROOT/'build/triplet-mac-victory-fixed/mac_rows.inc');lookup={v:i for i,v in enumerate(functions)}
 mapping={}
 for i,m in enumerate(meta):
  pose=m['pose'];pose=[pose] if isinstance(pose,int) else pose
  if all(isinstance(v,int) for v in pose):mapping[pose[-1]]=i
 rom=read_ines(ROOT/'assets/punchout.nes');base=extract_background(rom.prg);pal=read_fight_profiles(rom.prg)[0].masked
 chains=[rows[m['start']:m['start']+m['height']] for m in meta]
 additions=[]
 recipes={1:(0,1),3:(2,3),4:(2,4),96:(0,8,9,10,96),97:(0,8,11,12,97),7:(0,8,9,10,96,7),13:(0,8,11,12,97,13)}
 for pose in ((1,3,7,8,9,13,96,97) if a.defense_only else range(98)):
  if pose in mapping:continue
  bg=base;recipe=recipes.get(pose,(pose,))
  for value in recipe:bg,high=mac_background(rom,bg,value)
  pixels=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)[1];chain=[];occupied=[]
  for y in range(81,224):
   used=[x for x in range(60,216) if pixels[y][x] and pal[pixels[y][x]]!=pal[0]]
   occupied.append(used)
  ys=[y+81 for y,v in enumerate(occupied) if v]
  if not ys:origin=232;chain=[(0,72)]
  else:
   origin=min(ys)
   for y in range(origin,max(ys)+1):
    used=occupied[y-81];left=min(used) if used else 96
    assert not used or max(used)-left<32,(pose,y,used)
    sig=tuple(sorted(f' std Y+{x-left},r{REGS[rgb_to_uzebox332(NES_RGB[pal[pixels[y][x]]])]}' for x in used))
    if sig not in lookup:lookup[sig]=len(functions);functions.append(sig)
    chain.append((lookup[sig],left-24))
  mapping[pose]=len(meta);meta.append(dict(pose=list(recipe),start=0,origin=origin,height=len(chain)));chains.append(chain);additions.append(pose)
 normalized=[]
 for m,chain in zip(meta,chains):
  delta=min(x for row,x in chain)-80
  m['x_delta']=delta;normalized.append([(row,x-delta) for row,x in chain])
 packed,starts=pack(normalized)
 for i,m in enumerate(meta):m['start']=starts[i]
 report=dict(prototype=True,original_rom_sha256=hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest(),poses=len(meta),rows=len(functions),new_rows=len(functions)-1133,
  original_descriptor_rows=len(rows),normalized_descriptor_rows=len(packed),new_header_bytes=5*len(meta),packet_bytes=5*len(meta)+3*len(packed),added_native_poses=additions,native_mapping=mapping,
  context_completeness_verified=False)
 (out/'mac-animation.json').write_text(json.dumps(dict(poses=meta),indent=2)+'\n');(out/'mac-descriptors.json').write_text(json.dumps(packed)+'\n')
 (out/'functions.json').write_text(json.dumps(functions)+'\n');(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='native_mapping'},indent=2),flush=True)
if __name__=='__main__':main()
