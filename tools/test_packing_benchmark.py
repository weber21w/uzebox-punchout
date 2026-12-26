"""Measure and verify the experimental AVR pose decoder in the private emulator."""
import argparse
import json
import os
import struct
import socket
import time
from pathlib import Path

R = Path(__file__).resolve().parents[1]
O = R/'default/128k-avr-benchmark'
os.environ['PUNCHOUT_PROBE_DIR'] = str(O)
import playable_probe as p
p.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
from build_crowd_assets import descriptors


def write(region, address, data):
    for i in range(0, len(data), 256):
        reply=p.cmd(f'WRITE_MEM {region} {address+i} '+' '.join(map(str,data[i:i+256])))
        assert reply.get('written',len(data[i:i+256]))==len(data[i:i+256])


def read_spi(address, n):
    return b''.join(read_spi_regions([(address+i,min(256,n-i)) for i in range(0,n,256)]))


def read_spi_regions(regions):
    """Pipeline small batches of independent reads while the AVR is paused."""
    result=[]
    for i in range(0,len(regions),8):
        batch=regions[i:i+8]
        p.wire.write(''.join(f'READ_MEM SPIRAM {a} {n}\n' for a,n in batch).encode());p.wire.flush()
        for address,n in batch:
            reply=json.loads(p.wire.readline());assert reply.get('ok'),reply
            raw=bytes(reply['values']);assert len(raw)==n
            result.append(raw)
    return result


def put(name, value, size=1):
    write('SRAM', p.symbols[name], value.to_bytes(size,'little'))


def until(name):
    p.cmd(f'RUN_TO {p.symbols[name]//2}')
    deadline = time.monotonic()+60
    while time.monotonic()<deadline:
        if p.cmd('GET_STATE')['paused']:
            regs=p.cmd('READ_REGS')
            # This emulator marks a stopped PC with bit 16 internally.
            assert regs['pc']&0x7fff==p.symbols[name]//2,(name,regs,p.cmd('RUN_STATUS'))
            return
        time.sleep(.01)
    raise TimeoutError(name)


def measure(pose, mode, quiet, cold, profile=False):
    if mode==3 and cold:
        write('SPIRAM',122880,bytes([255])*512)
        write('SPIRAM',123392,bytes([255])*192)
        put('pb_next_slot',0)
    put('pb_pose',pose);put('pb_mode',mode);put('pb_quiet',quiet)
    put('pb_request',1 if cold else 2)
    until('pb_begin')
    begin = p.cmd('READ_REGS')['cycle']
    begin_field = p.cmd('GET_STATE')['frame']
    begin_vsync=p.var('vsync_counter',2)
    if profile:p.cmd('PROFILE CLEAR');p.cmd('PROFILE ON')
    until('pb_end')
    end = p.cmd('READ_REGS')['cycle']
    end_field = p.cmd('GET_STATE')['frame']
    end_vsync=p.var('vsync_counter',2)
    if profile:
        p.cmd('PROFILE OFF')
        (O/f'profile-pose-{pose:02}.json').write_text(json.dumps(p.cmd('PROFILE_TOP 32 CYCLES'),indent=2)+'\n')
    assert not p.var('pb_fault'),dict(pose=pose,fault=p.var('pb_fault'))
    result = dict(pose=pose, mode=mode, interrupts=not quiet, cold=cold,
                  cycles=(end-begin)&0xffffffff, fields=(end_vsync-begin_vsync)&65535,
                  emulator_frames=end_field-begin_field,field_counter='vsync_counter',
                  misses=p.var('pb_misses',2), hits=p.var('pb_hits',2),
                  retries=p.var('pb_retries',2))
    # Step beyond the end marker before asking for another operation.
    p.cmd('STEP_INTO')
    return result


def verify(match, selected=None, cached=False, profile=False, sequence=False):
    layout = json.loads((R/f'default/128k-packing-prototype/{match:02}.json').read_text())
    pf = (R/f'default/crowd-playable/PF{match:02}.DAT').read_bytes()
    image = (R/f'default/128k-packing-prototype/F{match:02}.bin').read_bytes()
    assert len(image)==131072
    regions = layout['regions']
    write('SPIRAM',0,image)
    write('SPIRAM',131072,pf)  # Independent raw oracle, not used by compressed reads.
    for name, value in [('pb_virtual',regions['virtual_fight']['offset']),
                        ('pb_cache',regions['virtual_read_cache']['offset']),
                        ('pb_destination',regions['opponent_back']['offset']),
                        ('pb_descriptor',struct.unpack_from('<I',pf,32)[0]-32768),
                        ('pb_raw',131072)]:
        put(name,value,4)
    put('pb_height',pf[12])
    prefix_bytes=struct.unpack_from('<I',pf,40)[0]-32768
    put('pb_blocks',(prefix_bytes+255)//256,2)
    put('pb_slots',96 if cached else 8)
    if cached:
        assert regions['crowd_profiles']['offset']+regions['crowd_profiles']['bytes']<=98304
        for name,value in [('pb_cache',98304),('pb_map',122880),('pb_tag_base',123392),('pb_destination',124928)]:put(name,value,4)
    poses = list(selected if selected is not None else range(layout['verified_poses']))
    if sequence and selected is None:poses.append(poses[0])
    cases=[]
    for pose in poses:
        off,n = struct.unpack_from('<HH',pf,320+pose*4)
        base = struct.unpack_from('<I',pf,32)[0]-32768
        rows = descriptors(pf[base+off:base+off+n],pf[12])
        expected = b''.join(pf[lo+hi*256+((flags>>7)<<16)-32768:
                               lo+hi*256+((flags>>7)<<16)-32768+32]
                            for lo,hi,flags in rows)
        trial=[]
        trials=([(3,0,not cases)] if sequence else
                [(3,1,True),(3,0,True),(3,0,False),(3,1,False)] if cached else
                [(0,1,True),(0,0,True),(0,0,False),(1,1,True),(2,1,True)])
        for mode,quiet,cold in trials:
            result=measure(pose,mode,quiet,cold,profile and cached and quiet and not cold)
            if mode==3:
                commands=p.read(p.symbols['po_commands'],pf[12]*6)
                cache=read_spi(98304,24576);patch=read_spi(124928,1024)
                actual=bytearray()
                for y in range(pf[12]):
                    lo,hi,flags=commands[y*6:y*6+3];address=lo+hi*256+((flags>>7)<<16)
                    if 98304<=address<122880:actual+=cache[address-98304:address-98304+32]
                    else:
                        assert 124928<=address<125952
                        actual+=patch[address-124928:address-124928+32]
                    assert flags&127==rows[y][2]&127
                assert actual==expected,(match,pose,mode,quiet)
            elif mode!=2:
                assert read_spi(regions['opponent_back']['offset'],len(expected))==expected,(match,pose,mode,quiet)
            else:
                commands=p.read(p.symbols['po_commands'],pf[12]*6)
                assert all(commands[y*6:y*6+3]==bytes(row) for y,row in enumerate(rows)),(match,pose,'legacy descriptors')
            trial.append(result)
        cases += trial
        if sequence:
            print(f'{match:02}/{pose:02}: transition {trial[0]["fields"]} fields; {trial[0]["misses"]} misses; exact',flush=True)
            continue
        print(f'{match:02}/{pose:02}: CPU {trial[0]["cycles"]:,}; '
              f'video {trial[1]["fields"]} fields / {trial[1]["retries"]} retries; '
              +(f'warm {trial[2]["fields"]} fields / {trial[3]["cycles"]:,} CPU clocks; ' if cached else
                f'raw stage {trial[3]["cycles"]:,}; legacy {trial[4]["cycles"]:,}; ')+'exact',flush=True)
    report=dict(match=match,passed=True,cases=cases,rows_verified=len(poses)*pf[12],sequence=sequence)
    (O/f'{match:02}-{"sequence-" if sequence else "cached-" if cached else ""}validation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('matches',type=int,nargs='*',default=[11])
    parser.add_argument('--poses',type=int,nargs='+')
    parser.add_argument('--cached',action='store_true')
    parser.add_argument('--profile',action='store_true')
    parser.add_argument('--sequence',action='store_true',help='Keep cache contents between successive poses; diagnostic FIFO eviction only.')
    args=parser.parse_args()
    try:
        p.cmd('PAUSE');p.cmd('BREAK CLEAR ALL');p.cmd('RASTER_BREAK CLEAR')
        p.cmd('EMU_SET frame_limiter 0')
        p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(180)
        assert p.var('pb_done')==1
        results=[verify(match,args.poses,args.cached or args.sequence,args.profile,args.sequence) for match in args.matches]
        p.cmd('SCANLINE_PROFILE ENABLE');p.run(3)
        rows=[]
        for y in range(15,247,16):
            rows += p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
        valid=[r for r in rows if r['valid']]
        # The legacy blank renderer's final end-of-field branch adds 3 clocks.
        assert len(valid)==232 and all(r['line_cycles']==1820 and not r['overrun'] for r in valid[:-1])
        assert valid[-1]['line_cycles']==1823
        p.cmd('SCANLINE_PROFILE DISABLE')
        heap=p.symbols['__heap_start']
        gap=p.read(heap,0x1100-heap)
        untouched=next((i for i,b in enumerate(gap) if b!=0xa5),len(gap))
        report=dict(passed=True,matches=results,scanline_cycles=1820,minimum_stack_gap=untouched,
                    diagnostic_only=True,full_game_flash_budget_verified=False)
        (O/('sequence-validation.json' if args.sequence else 'cached-validation.json' if args.cached else 'validation.json')).write_text(json.dumps(report,indent=2)+'\n')
        print('PASS, stack gap',untouched,flush=True)
    finally:
        p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1')
