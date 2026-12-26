"""Live regressions for referee trails, duplicate stars and Honda poses.

Optional arguments: prior UZE and ELF, used only to reproduce the referee
trails and second star request before checking the rebuilt cartridge.
Both cartridges must retain the filename PUNCHOUT.UZE for their SD resources.
--reuse-referee-captures rechecks existing paired screenshots without recapture.
"""
from playable_probe import *
from avr_tools import tool
from PIL import Image
import subprocess,sys

root=O.parents[1]
reuse_referee='--reuse-referee-captures' in sys.argv
if reuse_referee:sys.argv.remove('--reuse-referee-captures')
def use_symbols(path):
    entries={}
    for line in subprocess.check_output([tool('avr-nm'),'-n','-S',str(path)],text=True).splitlines():
        p=line.split()
        if len(p) in (3,4):entries[p[-1]]=int(p[0],16)&65535
    symbols.clear();symbols.update(entries)

def put(a,v):cmd(f'WRITE_MEM SRAM {a&4095} {v}')
def press(mask):cmd(f'SET_INPUT 0 {mask} 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
def load_match(cart,elf,match):
    assert cart.name.upper()=='PUNCHOUT.UZE','The game opens PUNCHOUT.UZE for its SD resources.'
    use_symbols(elf)
    cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd('EMU_SET resident_bootloader 1');cmd(f'LOAD_ROM WAIT {cart}');run(120)
    # Bootlib SD calls require the resident loader. Start its selected cartridge.
    press(8)
    for _ in range(12):
        if var('po_scene')==14 and var('po_enabled') and not var('po_loading'):break
        run(180)
    else:raise AssertionError(('title not ready',state()))
    put(symbols['po_opponent'],match);press(4)
    for _ in range(180):
        if var('po_enabled') and not var('po_loading') and not var('po_scene'):break
        run(20)
    else:raise AssertionError(state())
    press(8);run(8)
    core=next(a for n,a in symbols.items() if n=='core' or n.startswith('core.lto_priv.'))
    return core

def ram(core,a,v):put(core+(a if a<256 else a-512 if a<1024 else a-720),v)

def referee(cart,elf,label):
    file=O/f'referee-trail-{label}.png'
    if reuse_referee:
        assert file.exists();pose=56
    else:
        core=load_match(cart,elf,0)
        rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
        for offset,value in ((0,2),(4,0),(5,80),(6,44),(7,1)):put(rf+offset,value)
        ram(core,5,1);ram(core,0x300,0);run(4)
        pose=var('po_mac');assert 54<=pose<=60,(label,pose,state())
        cmd(f'SCREENSHOT {file}')
    im=Image.open(file).convert('RGB');w,h=im.size
    # The lower half contains emulator diagnostics; sample inside the ring.
    floor=im.getpixel((int(w*.73),int(h*.35)))
    strip=im.crop((int(w*.78),int(h*.36),int(w*.95),int(h*.42)))
    dirty=sum(c!=floor for c in strip.getdata())
    return dict(pose=pose,dirty_pixels_below_referee=dirty,strip_pixels=strip.width*strip.height)

def star(cart,elf):
    core=load_match(cart,elf,1)
    # Observe the native cue and credit before a later hit can remove the star.
    for a,v in ((0x90,0x81),(0x91,1),(0x92,200),(0x343,20),(0x344,3),(0x341,0),(0x342,0)):ram(core,a,v)
    last=0;starts=0;seen=[]
    for _ in range(32):
        run(1);left=read(symbols['fx_left']+1,1)[0]
        if left>last:starts+=1
        last=left;seen.append(left)
    assert read(core+0x142,1)==bytes((1,)),state()
    return dict(effect_starts=starts,counter_values=seen)

prior={}
if len(sys.argv)>2:
    prior['referee']=referee(Path(sys.argv[1]),Path(sys.argv[2]),'before')
    print('Prior referee',prior['referee'],flush=True)
    prior['star']=star(Path(sys.argv[1]),Path(sys.argv[2]))
    print('Prior star',prior['star'],flush=True)
    assert prior['referee']['dirty_pixels_below_referee']>0,prior
    assert prior['star']['effect_starts']==2,prior

cart=Path(sys.argv[3]) if len(sys.argv)>3 else O/'PUNCHOUT.UZE';elf=O/'Playable.elf'
fixed_ref=referee(cart,elf,'after');assert fixed_ref['dirty_pixels_below_referee']==0,fixed_ref
print('Fixed referee',fixed_ref,flush=True)
fixed_star=star(cart,elf);assert fixed_star['effect_starts']==1,fixed_star
print('Fixed star',fixed_star,flush=True)
core=load_match(cart,elf,2)
for a,v in ((0x90,0x8d),(0x91,0x80),(0x4a,0),(0x343,0x80),(0x344,0),(0x341,0)):ram(core,a,v)
mapping=(O/'PF02.DAT').read_bytes()[64:320];seen=set()
for _ in range(90):
    run(1);pose=var('po_pose')
    for selector in (0xc8,0xca):
        if pose==mapping[selector]:seen.add(selector)
assert seen=={0xc8,0xca},('Honda star reaction',seen,state())
cmd(f'SCREENSHOT {O/"honda-star-reaction-fixed.png"}')
for a,v in ((0x90,0x95),(0x91,0x80),(0x97,0),(0x98,0),(0x4a,0)):ram(core,a,v)
uppercut=False
for _ in range(150):
    run(1)
    if var('po_pose')==mapping[0x1a]:uppercut=True;break
assert uppercut,('Honda uppercut tail',state())
cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');cmd('PAUSE');assert not var('po_error'),state()
report=dict(passed=True,prior=prior,referee=fixed_ref,star=fixed_star,honda_selectors=sorted(seen|{0x1a}),scanline_cycles=1820)
(O/'referee-star-honda-emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
