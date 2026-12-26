"""ROM Mac poses with shared constant-color tails and 80-clock scanout slots."""
from pathlib import Path
import hashlib,json
from mac_row_compiler import compile_rows
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer, extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles, NES_RGB, rgb_to_uzebox332

def build(root,out,mode,include_block_recoil=False):
    rom=read_ines(root/'assets/punchout.nes');base=extract_background(rom.prg)
    palette=read_fight_profiles(rom.prg)[0].masked
    rows=[];xs=[];unique=[];lookup={};metadata=[]
    def intern(raw):
        if raw not in lookup:lookup[raw]=len(unique);unique.append(raw)
        return lookup[raw]
    blank=intern(bytes([1])*32);rows.append(blank);xs.append(72)
    poses=(0,16,21,25,31,10,12,6,43,44,60,64,14,23,47,48,51,59,61,62,63,2,4,15,20,18,24,29,30,17,22,26,32)
    # Original retreat and referee tile writes, composed with Mac at the rear.
    extras=[(p,) for p in range(72,85)] + [(72,p) for p in range(129,150)] + [(72,149,150),(72,149,150,148,152)] + [(72,149,150,148,152,153,p) for p in range(154,164)]
    # Complete ROM uppercut and guard poses, including every transition.
    selected=list(poses)+extras+[(85,),(86,),(87,)]+[11,95,94,35,36,37,38,39,40,41,42,45,46,19,28,88]
    if include_block_recoil:selected.append((94,5))
    for pose in selected:
        bg=base
        for tile_pose in pose if isinstance(pose,tuple) else (pose,):
            # $04 changes only part of the tired pose. The NES retains the
            # torso/legs written by $02; an empty baseline leaves visible holes.
            if tile_pose==4:bg,_=mac_background(rom,bg,2)
            bg,high=mac_background(rom,bg,tile_pose)
        _,pixels,_=Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)
        occupied={y:[x for x in range(60,216) if pixels[y][x] and palette[pixels[y][x]]!=palette[0]] for y in range(81,224)}
        ys=[y for y,v in occupied.items() if v]
        if not ys:
            metadata.append(dict(pose=pose,start=0,origin=232,height=1));continue
        top=min(ys);bottom=max(ys)+1
        # Preserve the ROM fall position, including art that leaves the bottom.
        origin=top;start=len(rows)
        for y in range(top,bottom):
            used=occupied[y];x=min(used) if used else 96
            assert not used or max(used)-x<32,(pose,y,used)
            raw=bytes(rgb_to_uzebox332(NES_RGB[palette[pixels[y][px]]]) if px in used else 1 for px in range(x,x+32))
            if isinstance(pose,tuple) and len(pose)>1 and pose[0]==72 and y<190:raw=bytes(255 if c==114 else c for c in raw)
            rows.append(intern(raw));xs.append(x-24)
        metadata.append(dict(pose=pose,start=start,origin=origin,height=bottom-top))
    # Reuse identical descriptor runs (especially legs shared by punch poses).
    # Pair row IDs with x origins: matching pixels alone may have shifted art.
    chains=[]
    for m in metadata:
        seq=list(zip(rows[m['start']:m['start']+m['height']],xs[m['start']:m['start']+m['height']]))
        chains.append((seq,{len(chains):0}))
    # A full pose can be contained inside another descriptor run.
    # Merge those before suffix packing; row IDs and origins must both match.
    while True:
        found=False
        for a,(small,si) in enumerate(chains):
            for b,(large,li) in enumerate(chains):
                if a==b or len(small)>len(large):continue
                offset=next((i for i in range(len(large)-len(small)+1) if large[i:i+len(small)]==small),None)
                if offset is None:continue
                li.update({k:v+offset for k,v in si.items()})
                chains.pop(a);found=True;break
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
        left,li=chains[a];right,ri=chains[b];offset=len(left)-n
        merged=(left+right[n:],{**li,**{k:v+offset for k,v in ri.items()}})
        chains=[c for j,c in enumerate(chains) if j not in (a,b)]+[merged]
    rows=[blank];xs=[72]
    for seq,indices in chains:
        for k,v in indices.items():metadata[k]['start']=len(rows)+v
        rows.extend(v[0] for v in seq);xs.extend(v[1] for v in seq)
    colors=sorted(set(c for row in unique for c in row)-{1})
    registers={0:16,114:17,183:19,255:18,23:20}
    assert set(colors)<=registers.keys(),colors
    header=[f'#define PO_MAC_PLANE_SIZE {len(rows)}','#include <avr/pgmspace.h>','#define PO_OPPONENTS 14','#define PO_MAC_XMIN -18','#define PO_MAC_XMAX 18',
        'extern const uint16_t po_mac_rows[] PROGMEM;']
    if include_block_recoil:header.append(f'#define PO_MAC_BLOCK_RETURN {len(metadata)-1}')
    (out/'assets.h').write_text('\n'.join(header)+'\n')
    (out/'mac-descriptors.json').write_text(json.dumps(list(zip(rows,xs))))
    functions=[tuple(f' std Y+{x},r{registers[c]}' for x,c in enumerate(raw) if c!=1) for raw in unique]
    code, stats = compile_rows(functions, [blank])
    code=[('.global '+line[:-1]+'\n'+line) if line.startswith('po_mac_row_') and line.endswith(':') else line for line in code]
    (mode/'mac_rows.inc').write_text('\n'.join(code)+'\n')
    (out/'mac-animation.json').write_text(json.dumps(dict(poses=metadata,unique_rows=len(unique),row_slot_cycles=80, **stats),indent=2))
    print('Mac poses',poses,'unique rows',len(unique),'drawing bytes',stats['drawing_bytes'],'shared tails',stats['shared_tails'],flush=True)

def ensure_block_recoil(root):
    """Build the shipping Mac descriptors without changing captured base intros."""
    out=root/'build/block-recoil-assets';mode=out/'PlayableMode'
    inputs=['assets/punchout.nes','tools/build_playable_mac.py','tools/mac_row_compiler.py',
        'tools/build_animation_demo.py','tools/build_spi_fight_assets.py','tools/extract_chr_graphics.py',
        'tools/extract_palette_profiles.py','tools/build_crowd_assets.py',
        'tools/build_uppercut_return.py','tools/nes_fight_reference.py','tools/capture_bout_intros.py','tools/screen_capture.py']
    hashes={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in inputs}
    names=('assets.h','mac-descriptors.json','mac-animation.json','PlayableMode/mac_rows.inc','uppercut-return.json')
    stamp=out/'validation.json'
    if stamp.exists():
        previous=json.loads(stamp.read_text())
        if previous.get('inputs')==hashes and all((out/name).exists() and
            hashlib.sha256((out/name).read_bytes()).hexdigest()==previous.get('outputs',{}).get(name) for name in names):return out
    mode.mkdir(parents=True,exist_ok=True);build(root,out,mode,include_block_recoil=True)
    from build_uppercut_return import extend
    extend(root,out)
    stamp.write_text(json.dumps(dict(passed=True,inputs=hashes,
        outputs={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in names}),indent=2)+'\n')
    return out



