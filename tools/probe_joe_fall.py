"""Capture the live Joe fall and referee announcement in the private emulator."""
import hashlib,json,struct,re
from pathlib import Path
import playable_probe as p

O=p.O
def put(address,value):
    if isinstance(value,int):value=bytes((value&255,))
    p.cmd(f'WRITE_MEM SRAM {address&4095} '+' '.join(map(str,value)))
core=p.symbols['core'];rf=core+int(re.search(r'\.word\s+(\d+)',(O/'flow-offsets.s').read_text())[1])
def ram(a,v):put(core+(a if a<256 else a-512 if a<1024 else a-720),v)
p.cmd('PAUSE');p.cmd('WATCH CLEAR ALL');p.cmd('BREAK CLEAR ALL');p.cmd('EMU_SET frame_limiter 0')
p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(1200)
put(p.symbols['po_opponent'],0);p.cmd('SET_INPUT 0 4 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(250)
assert p.var('po_enabled') and not p.var('po_scene'),p.state()
# Third knockdown goes through the live fall, walk-out, and TKO announcement.
# A TKO has no get-up health; seed the same referee state as StartOpponentKnockdown.
for offset,value in ((0,1),(1,0),(2,0),(4,0),(5,232),(6,0),(7,1),(8,0),(9,3),(10,2),(11,1),(12,0)):put(rf+offset,value)
ram(0x90,0x82);ram(5,1);ram(0x300,0);ram(0x3d1,3)
records=[];last=None;fall_poses=set();captured=set();announcement_checked=False
for field in range(380):
    p.run(1)
    record={name:p.var(name,2 if name=='po_y' else 1) for name in ('po_pose','po_x','po_y','po_mac','po_phase','po_scene','po_error')}
    record['flow']=list(p.read(rf,8));record['field']=field
    assert not record['po_error'] and not record['po_scene'],record
    if record['po_phase']==1:fall_poses.add(record['po_pose'])
    key=tuple(record[n] for n in ('po_pose','po_x','po_y','po_mac','po_phase'))
    if key!=last:
        records.append(record)
        if record['po_phase']==1 and record['po_pose'] not in captured:
            p.cmd(f'SCREENSHOT {O/f"joe-fall-{field:03}.png"}')
            captured.add(record['po_pose'])
        print(record,flush=True);last=key
    if record['po_phase']==5 and 44<=record['flow'][6]<70 and not announcement_checked:
        palette=p.read(p.symbols['po_palette'],256)
        pf=(O/'PF00.DAT').read_bytes();checks=0
        for start,size in ((19024,1536),(20560,1536),(22096,256)):
            pixels=b''.join(bytes(p.cmd(f'READ_MEM SPIRAM {start+i} {min(256,size-i)}')['values']) for i in range(0,size,256))
            for value in pixels:
                for code in (value,((value&15)<<4)|(value>>4)):
                    assert palette[code]==pf[48+(code>>4)],('announcement color',start,code,palette[code],pf[48+(code>>4)])
                    checks+=1
        p.cmd(f'SCREENSHOT {O/"joe-tko-colors.png"}');announcement_checked=True
    if record['po_phase']==5 and record['flow'][6]>=80:break
(O/'joe-fall-probe.json').write_text(json.dumps(records,indent=2)+'\n')
assert {20,21,22,23,24}<=fall_poses and announcement_checked
report=dict(passed=True,fall_poses=sorted(fall_poses),live_announcement_pixels_checked=checks,
    original_knockdown_script=True,tko_reached=True,
    elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'joe-fall-tko-validation.json').write_text(json.dumps(report,indent=2)+'\n')
p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1')
