"""Exercise a demo in an already-running CUzeBox development API instance."""
import argparse
import json
import socket
import time
import re
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',type=int,default=24683)
    a=p.parse_args()
    out=Path(__file__).resolve().parents[1]/'build/animation-demo'
    sock=socket.create_connection(('127.0.0.1',a.port),timeout=10)
    wire=sock.makefile('rwb',buffering=0)
    print(wire.readline().decode().strip())
    def command(text):
        wire.write((text+'\n').encode())
        result=json.loads(wire.readline())
        assert result.get('ok'),result
        return result
    def run(n):
        command(f'RUN_FRAMES {n}')
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            state=command('GET_STATE')
            if state['paused'] and not state['run_frames_remaining']:return
            time.sleep(.02)
        raise AssertionError('Emulator did not finish frame run')
    source=(out/'demo_assets.h').read_text()
    def array(name):
        return [int(v) for v in re.search(r'\b'+name+r'\[\] PROGMEM = \{(.*?)\};',source,re.S)[1].replace('\n','').split(',') if v]
    linkmap=(out/'PunchOutDemo.map').read_text()
    def address(name):
        return int(re.search(r'0x([0-9a-f]+)\s+'+name+r'\s',linkmap)[1],16)&0xffff
    base=array('demo_base');positions=array('demo_positions');patches=array('demo_frames')
    durations=array('demo_durations')
    expected=[]
    for frame in range(len(durations)):
        tiles=base.copy()
        for i,pos in enumerate(positions): tiles[pos]=patches[frame*len(positions)+i]
        pointers=[address('demo_tiles')+tile*64 for tile in tiles]
        expected.append(bytes(v for ptr in pointers for v in (ptr&255,ptr>>8)))
    def vram():
        data=bytearray()
        for offset in range(0,1680,128):
            result=command(f'READ_MEM SRAM {address("vram")+offset} {min(128,1680-offset)}')
            data.extend(result['values'])
        assert bytes(data) in expected,'VRAM is not a complete expected frame'
        return bytes(data)
    command('PAUSE')
    command(f'LOAD_ROM WAIT {out / "PunchOutDemo.uze"}')
    run(8)
    print(command(f'SCREENSHOT {out / "emulator-idle.png"}'))
    first=vram()
    run(74)
    print(command(f'SCREENSHOT {out / "emulator-punch.png"}'))
    assert vram()!=first,'Animation did not advance'
    command('SET_INPUT 0 8 2');run(4)
    paused=vram();run(40)
    assert vram()==paused,'Start failed to pause'
    command('SET_INPUT 0 4 2');run(4)
    assert vram()==expected[0],'Select failed to restart'
    run(24)
    assert vram()==expected[0],'Restart unexpectedly unpaused'
    command('SET_INPUT 0 8 2');run(25)
    assert vram()!=expected[0],'Start failed to resume'
    seen=set()
    for _ in range(sum(durations)//5+2):
        run(5);seen.add(expected.index(vram()))
    assert len(seen)==len(set(expected)),(seen,len(set(expected)))
    report={'rom':command('GET_ROM_INFO'),'complete_vram_matches':True,
            'pause_restart_resume':True,'distinct_frames_observed':len(seen)}
    command('SCANLINE_PROFILE ENABLE');run(3)
    rows=[]
    for start in range(24,240,16):
        rows.extend(command(f'SCANLINE_PROFILE ROWS {start} {min(16,240-start)}')['rows'])
    assert all(r['valid'] and r['line_cycles']==1820 and r['overrun']==0 for r in rows),rows
    report['active_scanline_cycles']=1820
    report['scanlines_checked']=len(rows)
    command('SCANLINE_PROFILE DISABLE')
    (out/'emulator-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
    sock.close()

if __name__=='__main__':main()
