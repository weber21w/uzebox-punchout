"""Compare exported match writes with the original AVR initializer in situ."""
from playable_probe import *
from pose_avr_test_cpu import load
import hashlib,struct,time
R=Path(__file__).resolve().parents[1];I=R/'build/match-initializers'
program,linked=load(O/'Playable.elf')
core=next(a&65535 for n,a in linked.items() if n=='core' or n.startswith('core.lto_priv.'))
size=json.loads((I/'validation.json').read_text())['core_size']
entry=linked['prepare']//2;reports=[]
for match in range(14):
    cmd('PAUSE');cmd('BREAK TEMP CLEAR');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0')
    cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');cmd('SET_INPUT 0 0 2')
    for _ in range(6):run(200)
    assert var('po_scene')==14,state()
    before=bytearray(read(core,size));expected=bytearray(before)
    data=(I/f'init-{match:02}.bin').read_bytes();at=0
    while True:
        off,n=struct.unpack_from('<HB',data,at);at+=3
        if off==65535:assert not n and at==len(data);break
        expected[off:off+n]=data[at:at+n];at+=n
    # The cartridge then replaces the original crowd/clock phase bytes.
    pf=(O/f'PF{match:02}.DAT').read_bytes();expected[0x42:0x44]=pf[21:23]
    cmd(f'WRITE_MEM SRAM {symbols["po_opponent"]&4095} {match}')
    cmd('SET_INPUT 0 4 4');cmd(f'RUN_TO {entry}')
    deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        if cmd('GET_STATE')['paused']:break
        time.sleep(.01)
    else:raise RuntimeError('Initializer completion was not reached')
    actual=read(core,size)
    assert len(actual)==len(expected)==size,(match,'truncated core read')
    differences=[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
    assert not differences,(match,differences[:20])
    reports.append(dict(match=match,bytes_checked=size,initializer_bytes=len(data)))
    print(reports[-1],flush=True)
cmd('BREAK TEMP CLEAR');cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
report=dict(passed=True,matches=reports,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    scope='Original AVR PO_StartMatch plus the cartridge phase overwrite; pause before first presentation. Every core byte compared.')
(I/'emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)
