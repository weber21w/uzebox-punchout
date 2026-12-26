import socket,json,time,re,os
from pathlib import Path
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',str(Path(__file__).resolve().parents[1]/'default/playable')))
symbols={}
for l in (O/'symbols.txt').read_text().splitlines():
 p=l.split()
 if len(p)==4:symbols[p[3]]=int(p[0],16)&65535
 elif len(p)==3:symbols[p[2]]=int(p[0],16)&65535
port=int(os.environ.get('PUNCHOUT_API_PORT','19001'))
sock=socket.create_connection(('127.0.0.1',port),timeout=30);sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);wire=sock.makefile('rwb');wire.readline()
def cmd(s):
 wire.write((s+'\n').encode());wire.flush();r=json.loads(wire.readline());assert r.get('ok'),r;return r
def run(n):
 cmd(f'RUN_FRAMES {n}');start=time.monotonic()
 while time.monotonic()-start<45:
  r=cmd('GET_STATE')
  if r['paused'] and not r['run_frames_remaining']:return
  time.sleep(.01)
 raise RuntimeError('timeout')
def read(a,n):
 a&=4095
 if a+n>4096:return read(a,4096-a)+read(0,n-(4096-a))
 if n>256:return read_region('SRAM',a,n)
 return bytes(cmd(f'READ_MEM SRAM {a} {n}')['values'])

def read_region(region,address,count):
 """Pipeline reads within CUEX's eight-command receive budget."""
 output=bytearray()
 for first in range(0,count,2048):
  chunks=[(address+j,min(256,count-j)) for j in range(first,min(first+2048,count),256)]
  wire.write(''.join(f'READ_MEM {region} {a} {n}\n' for a,n in chunks).encode());wire.flush()
  for a,n in chunks:
   reply=json.loads(wire.readline());assert reply.get('ok'),reply
   assert reply['addr']==a and reply['len']==n,('out-of-order memory response',region,a,n,reply)
   values=reply['values'];assert len(values)==n,('short memory response',region,a,n,len(values))
   output.extend(values)
 return bytes(output)

def read_regions(region,ranges):
 """Read sparse paused-machine ranges within the API's eight-command budget."""
 output=[]
 for first in range(0,len(ranges),8):
  chunks=ranges[first:first+8]
  assert all(0<n<=256 for _,n in chunks)
  wire.write(''.join(f'READ_MEM {region} {a} {n}\n' for a,n in chunks).encode());wire.flush()
  for a,n in chunks:
   reply=json.loads(wire.readline());assert reply.get('ok'),reply
   assert reply['addr']==a and reply['len']==n,('out-of-order sparse response',region,a,n,reply)
   values=reply['values'];assert len(values)==n
   output.append(bytes(values))
 return output
def var(n,size=1):return int.from_bytes(read(symbols[n],size),'little')
def state():return {n:var(n,2 if n in ('po_ticks','po_missed','po_sd_reads') else 1) for n in ('po_page','po_error','po_ticks','po_missed','po_sd_reads','po_loading','po_enabled','po_pose','po_mac','po_action','po_phase','po_health','po_opp_health','po_opponent')}
if __name__=='__main__':
 cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(600)
 print(state(),flush=True);cmd('SET_INPUT 0 8 2');run(30);print(state(),flush=True)
 cmd('SCANLINE_PROFILE ENABLE');run(60);print(state(),flush=True)
 rows=[]
 for i in range(0,256,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {i} 16')['rows']
 print([(r['row'],r.get('line_cycles'),r.get('overrun')) for r in rows if r['valid']][:15],flush=True)
 cmd(f'SCREENSHOT {O/"playable.png"}')
