"""Measure logical updates per published fighter frame in the normal cartridge.

Unlike PO_Frame boundary replays, this follows the unmodified game loop and
records every completed rendering pass. Loading is excluded from measurement.
"""
import argparse,hashlib,json,os,socket,time
from pathlib import Path
R=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('matches',nargs='*',type=int,default=[2,4,11])
parser.add_argument('--samples',type=int,default=180)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
os.environ.setdefault('PUNCHOUT_PROBE_DIR',str(R/'default/training-runtime'))
import playable_probe as p
p.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
def until(address):
    p.cmd(f'RUN_TO {address//2}');end=time.monotonic()+120
    while time.monotonic()<end:
        if p.cmd('GET_STATE')['paused']:return
        time.sleep(.005)
    raise TimeoutError(address)
results=[]
try:
    for match in args.matches:
        for command in ('PAUSE','WATCH CLEAR ALL','BREAK CLEAR ALL','RASTER_BREAK CLEAR','EMU_SET frame_limiter 0'):
            p.cmd(command)
        p.cmd(f'LOAD_ROM WAIT {p.O/"PUNCHOUT.UZE"}');p.run(1200)
        assert p.var('po_scene')==14
        p.cmd(f'WRITE_MEM SRAM {p.symbols["po_opponent"]&4095} {match}')
        p.cmd('SET_INPUT 0 4 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(200)
        assert not p.var('po_scene') and not p.var('po_error')
        rows=[]
        for i in range(args.samples+1):
            p.cmd('STEP_INTO')
            until(p.symbols['po_crowd_frame_done'])
            regs=p.cmd('READ_REGS');ram=p.read(p.symbols['core'],256)
            row=dict(cycle=regs['cycle'],ticks=p.var('po_ticks',2),epoch=p.var('po_epoch'),
                     pose=p.var('po_pose'),mac=p.var('po_mac'),phase=p.var('po_phase'),
                     opponent_state=ram[0x90],opponent_script_pose=ram[0xA1],
                     mac_state=ram[0x50],missed=p.var('po_missed',2))
            if rows:
                row['updates']=(row['ticks']-rows[-1]['ticks'])&65535
                row['cycles']=(row['cycle']-rows[-1]['cycle'])&0xffffffff
            rows.append(row)
        hist={str(n):sum(r.get('updates')==n for r in rows[1:]) for n in sorted(set(r['updates'] for r in rows[1:]))}
        result=dict(match=match,update_histogram=hist,max_updates=max(r['updates'] for r in rows[1:]),rows=rows)
        results.append(result);print(dict(match=match,update_histogram=hist),flush=True)
finally:
    p.cmd('PAUSE');p.cmd('BREAK CLEAR ALL');p.cmd('EMU_SET frame_limiter 1')
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(dict(scope=__doc__.strip(),cartridge_sha256=hashlib.sha256((p.O/'PUNCHOUT.UZE').read_bytes()).hexdigest(),results=results),indent=2)+'\n')
