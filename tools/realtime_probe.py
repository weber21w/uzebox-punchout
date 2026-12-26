import socket,json,re,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'default/realtime'
m=(OUT/'Realtime.map').read_text()
def addr(n):return int(re.search(r'0x([0-9a-f]+)\s+'+n+r'\s',m)[1],16)&65535
sock=socket.create_connection(('127.0.0.1',19001),timeout=30);sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);wire=sock.makefile('rwb');wire.readline()
def cmd(s):
 wire.write((s+'\n').encode());wire.flush();r=json.loads(wire.readline());assert r.get('ok'),r;return r
def run(n):
 cmd(f'RUN_FRAMES {n}');deadline=time.monotonic()+40
 while time.monotonic()<deadline:
  r=cmd('GET_STATE')
  if r['paused'] and not r['run_frames_remaining']:return
  time.sleep(.01)
 raise AssertionError('run timeout')
def read(region,a,n):
 if region=='SRAM':a&=4095
 return b''.join(bytes(cmd(f'READ_MEM {region} {a+i} {min(256,n-i)}')['values']) for i in range(0,n,256))
def var(n,size=1):return int.from_bytes(read('SRAM',addr(n),size),'little')
if __name__=='__main__':
 cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {ROOT/"default/PUNCHOUT.UZE"}');run(600)
 print({n:var(n,2 if n in ('po_ticks','po_sd_reads') else 1) for n in ('po_enabled','po_error','po_ticks','po_sd_reads','po_pose','po_mac','po_x','po_y')},flush=True)
 cmd('SCANLINE_PROFILE ENABLE');run(3)
 rows=[]
 for start in range(0,256,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {start} 16')['rows']
 (OUT/'scanlines-debug.json').write_text(json.dumps(rows,indent=2));print([(r['row'],r.get('line_cycles'),r.get('valid')) for r in rows[20:30]],flush=True)
 cmd(f'SCREENSHOT {OUT/"debug.png"}')



