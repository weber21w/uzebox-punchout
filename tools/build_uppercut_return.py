"""Append native full-evasion return descriptors, reusing existing pixel rows."""
import json
from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer,extract_background
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles,NES_RGB,rgb_to_uzebox332
from nes_fight_reference import NesFight,capture

def extend(root,out):
    meta=json.loads((out/'mac-animation.json').read_text())
    descriptors=json.loads((out/'mac-descriptors.json').read_text())
    # The row IDs can be recovered from the same original art used to build
    # these descriptors. No assembly row function or descriptor row changes.
    rom=read_ines(root/'assets/punchout.nes');base=extract_background(rom.prg)
    palette=read_fight_profiles(rom.prg)[0].masked;lookup={}
    def pixels(bg,high):
        return Renderer(rom.chr_rom,bg).render(bytes([248])*256,5,high&31)[1]
    def chain(image):
        occupied={y:[x for x in range(60,216) if image[y][x] and palette[image[y][x]]!=palette[0]] for y in range(81,224)}
        ys=[y for y,x in occupied.items() if x]
        if not ys:return 232,[(bytes([1])*32,72)]
        top=min(ys);bottom=max(ys)+1;result=[]
        for y in range(top,bottom):
            used=occupied[y];left=min(used) if used else 96
            assert not used or max(used)-left<32
            raw=bytes(rgb_to_uzebox332(NES_RGB[palette[image[y][x]]]) if x in used else 1 for x in range(left,left+32))
            result.append((raw,left-24))
        return top,result
    for old in meta['poses']:
        bg=base
        for pose in old['pose'] if isinstance(old['pose'],list) else (old['pose'],):
            if pose==4:bg,_=mac_background(rom,bg,2)
            bg,high=mac_background(rom,bg,pose)
        origin,raws=chain(pixels(bg,high))
        # Referee overlays use recolored rows; Mac-only poses suffice here.
        if isinstance(old['pose'],list) and len(old['pose'])>1 and old['pose'][0]==72:continue
        assert origin==old['origin'] and len(raws)==old['height']
        for (raw,x),(row,stored_x) in zip(raws,descriptors[old['start']:old['start']+old['height']]):
            assert x==stored_x
            if raw in lookup:assert lookup[raw]==row
            lookup[raw]=row
    entry=bytearray(capture(0)['handoff_ram']);entry[0x342]=3;entry[0x348]=0
    native=NesFight(0,entry);bg=base;returns={};trace=[]
    for tick in range(1,83):
        ram=native.frame(16 if tick<=2 else 0)
        bg,high=mac_background(rom,bg,ram[0x61])
        if tick<45:continue
        origin,raws=chain(pixels(bg,high))
        rows=[[lookup[raw],x] for raw,x in raws] # Missing art must fail, never add flash silently.
        start=next(i for i in range(len(descriptors)-len(rows)+1) if descriptors[i:i+len(rows)]==rows)
        timer=82-tick
        returns[timer]=dict(pose=['uppercut-miss',ram[0x61]],start=start,origin=origin,height=len(rows))
        trace.append(dict(update=tick,timer=timer,pose=ram[0x61],x=176-ram[0x15]))
    first=len(meta['poses']);meta['poses'] += [returns[t] for t in range(38)]
    assert len(meta['poses'])*4+len(descriptors)*3<=12288
    (out/'mac-animation.json').write_text(json.dumps(meta,indent=2)+'\n')
    with (out/'assets.h').open('a') as f:f.write(f'\n#define PO_MAC_STAR_MISS_BASE {first}\n')
    report=dict(passed=True,first_pose=first,poses_added=38,pixel_rows_added=0,descriptor_rows_added=0,
        descriptor_bytes_added=152,common_bytes=len(meta['poses'])*4+len(descriptors)*3,trace=trace)
    (out/'uppercut-return.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
