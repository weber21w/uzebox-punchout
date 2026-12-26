"""Validate real SD loads, SPI cache contents, controls and timing via CUzeBox."""
import argparse, json, re, socket, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'default/gallery'
manifest=json.loads((OUT/'manifest.json').read_text())
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--smoke',action='store_true',help='Check eight displayed frames and a cache reload per opponent')
args=parser.parse_args()
linkmap=(OUT/'PunchOutGallery.map').read_text()
def address(name):
    return int(re.search(r'0x([0-9a-f]+)\s+'+name+r'\s',linkmap)[1],16)&65535
sock=socket.create_connection(('127.0.0.1',24689),timeout=30)
sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
wire=sock.makefile('rwb'); wire.readline()
def command(text):
    wire.write((text+'\n').encode()); wire.flush(); result=json.loads(wire.readline())
    assert result.get('ok'),result
    return result
def run(n):
    command(f'RUN_FRAMES {n}')
    deadline=time.monotonic()+40
    while time.monotonic()<deadline:
        state=command('GET_STATE')
        if state['paused'] and not state['run_frames_remaining']: return
        time.sleep(.01)
    raise AssertionError('Emulator frame run timed out')
def read(region,addr,length):
    # CUzeBox exposes its SRAM backing array, indexed by data address & 0xfff.
    if region=='SRAM': addr &= 4095
    return bytes(command(f'READ_MEM {region} {addr} {length}')['values'])
def var(name,length=1): return int.from_bytes(read('SRAM',address(name),length),'little')
def state():
    names=['gallery_error','gallery_opponent','gallery_frame','gallery_slot']
    start=min(address(n) for n in names); end=max(address(n) for n in names)+2
    values=read('SRAM',start,end-start)
    def value(name,size=1):
        offset=address(name)-start
        return int.from_bytes(values[offset:offset+size],'little')
    assert value('gallery_error')==0,('gallery_error',value('gallery_error'))
    return value('gallery_opponent'),value('gallery_frame',2),value('gallery_slot'),var('m74_config')
command('PAUSE'); command('EMU_SET frame_limiter 0')
command(f'LOAD_ROM WAIT {ROOT/"default/PUNCHOUT.UZE"}')
seen=set(); data=[(OUT/p['file']).read_bytes() for p in manifest['profiles']]
total=14*8 if args.smoke else manifest['total_frames']
deadline=time.monotonic()+max(900,total*6)
while len(seen)<total and time.monotonic()<deadline:
    run(4)
    opponent,frame,slot,config=state()
    if not config&1: continue
    assert frame<manifest['profiles'][opponent]['frames']
    key=(opponent,frame)
    if args.smoke and frame>=8: continue
    if key in seen: continue
    expected=data[opponent][512+frame*18944:512+(frame+1)*18944]
    pointer=var('m74_m4_addr',2)+(var('m74_m4_bank')<<16)
    # Main code advances its counters before waiting for the next VBlank flip.
    if pointer!=slot*18944+512: continue
    assert read('SRAM',var('m74_paddr',2),16)==expected[:16],('palette',key)
    for offset in (0,512,4096,8192,16384,18560):
        assert read('SPIRAM',slot*18944+offset,128)==expected[offset:offset+128],('SPI cache',key,offset)
    seen.add(key)
    if frame==0:
        print(opponent,manifest['profiles'][opponent]['name'],'SD/SPI verified',flush=True)
        command(f'SCREENSHOT {OUT/f"runtime-{opponent:02d}.png"}')
    if args.smoke and frame==7:
        assert all((opponent,f) in seen for f in range(8)),('missed smoke frame',opponent)
        if opponent<13:
            command('SET_INPUT 0 128 2'); run(4)
assert len(seen)==total,(len(seen),total)
# Pause then switch opponents while paused; verify restart preserves pause.
command('SET_INPUT 0 8 2'); run(4)
before=state()[:2]; run(45); assert state()[:2]==before
command('SET_INPUT 0 128 2'); run(4)
for _ in range(300):
    run(8)
    if state()[3]&1: break
assert state()[0]==(before[0]+1)%14
command('SET_INPUT 0 4 2'); run(4)
for _ in range(300):
    run(8)
    if state()[3]&1: break
assert state()[:2]==(0,0)
run(40); assert state()[:2]==(0,0)
command('SCANLINE_PROFILE ENABLE');run(3)
rows=[]
for start in range(24,240,16):
    rows.extend(command(f'SCANLINE_PROFILE ROWS {start} {min(16,240-start)}')['rows'])
assert all(r['valid'] and r['line_cycles']==1820 and r['overrun']==0 for r in rows),rows
command('SCANLINE_PROFILE DISABLE')
report={'frames_observed':len(seen),'opponents':14,'SD_to_SPI_samples_match':True,
        'scope':'first eight frames and cache reload per opponent' if args.smoke else 'all frames',
        'controls_pass':True,'scanlines_checked':len(rows),'cycles_per_line':1820,
        'rom':command('GET_ROM_INFO')}
(OUT/('emulator-smoke-validation.json' if args.smoke else 'emulator-validation.json')).write_text(json.dumps(report,indent=2)+'\n')
command('EMU_SET frame_limiter 1')
print(json.dumps(report),flush=True)
