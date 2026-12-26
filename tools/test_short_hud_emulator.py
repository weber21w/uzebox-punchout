"""Verify live HUD pixels, pause restoration, and eight scanlines returned."""
import argparse, ast, hashlib, json, re, subprocess, time
from pathlib import Path
from avr_tools import tool
from compact_hud import source
from pose_avr_test_cpu import load
import playable_probe as p

R=Path(__file__).resolve().parents[1];O=p.O
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--baseline-dir',type=Path,default=R/'build/hud-16-analysis/baseline-200')
baseline_dir=parser.parse_args().baseline_dir
assert json.loads((O/'budget.json').read_text())['display_lines']==192
fields=['mac_stars','mac_hearts','mac_stamina','opponent_stamina','clock_min','clock_sec','round','score_digits']
tree=ast.parse((R/'tools/build_playable.py').read_text())
node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
flags=eval(compile(ast.Expression(node.value),'flags','eval'),dict(O=O,K=R/'kernel',sys=__import__('sys')))
(O/'short-hud-offsets.c').write_text('#include <stddef.h>\n#include "PunchOutCore.h"\nconst unsigned offsets[]={'+','.join('offsetof(PunchOutCore,'+f+')' for f in fields)+'};\n')
subprocess.run([tool('avr-gcc'),*flags,'-fno-lto','-S',str(O/'short-hud-offsets.c'),'-o',str(O/'short-hud-offsets.s')],check=True)
offsets=dict(zip(fields,map(int,re.findall(r'\.word\s+(\d+)',(O/'short-hud-offsets.s').read_text()))));assert len(offsets)==len(fields)
report=json.loads((O/'ring-spi-report.json').read_text());lookup=[bytes(t) for t in report['lookup']]
glyphs=(O/'ring-spi-00.bin').read_bytes()[6400:]


def put(address,data):
 if isinstance(data,int):data=bytes((data,))
 p.cmd(f'WRITE_MEM SRAM {address&4095} '+' '.join(map(str,data)))


def until(pc):
 p.cmd(f'RUN_TO {pc//2}');deadline=time.monotonic()+45
 while not p.cmd('GET_STATE')['paused']:
  assert time.monotonic()<deadline,'HUD breakpoint timeout';time.sleep(.005)


def spi(address,size):
 return b''.join(bytes(p.cmd(f'READ_MEM SPIRAM {address+i} {min(256,size-i)}')['values']) for i in range(0,size,256))


def enter(directory):
 p.cmd('PAUSE');p.cmd('BREAK CLEAR ALL');p.cmd('WATCH CLEAR ALL');p.cmd('RASTER_BREAK CLEAR')
 p.cmd(f'LOAD_ROM WAIT {directory/"PUNCHOUT.UZE"}');p.cmd('SET_INPUT 0 0 2');p.run(1200)
 p.cmd('SET_INPUT 0 4 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(200)
 assert not p.var('po_scene') and not p.var('po_error'),p.state()


def glyph(pixels,cell,tile):
 x=(cell%32-1)*8;y=cell//32*8-20
 for dy in range(8):
  for dx in range(8):
   b=glyphs[tile*16+dy*2+dx//4];color=(b>>(6-2*(dx%4)))&3
   pixels[(y+dy)*240+x+dx]=report['hud_colors'][color]


def scanout(directory):
 program,symbols=load(directory/'Playable.elf')
 p.symbols.clear();p.symbols.update({k:v&65535 for k,v in symbols.items()})
 enter(directory);put(p.symbols['po_pause'],1);p.run(3)
 end=next(a for a in sorted(program) if a>symbols['po_body_pixels_done'] and program[a][0]=='ret')
 samples=[]
 for _ in range(3):
  until(symbols['sub_video_realtime']);first=p.cmd('READ_REGS')['cycle']
  until(end);last=p.cmd('READ_REGS')['cycle'];samples.append((last-first)&0xffffffff)
 assert len(set(samples))==1,samples
 return dict(cycles=samples[0],display_lines=p.var('render_lines_count'))


try:
 p.cmd('EMU_SET frame_limiter 0');enter(O);core=p.symbols['core'];reads=p.var('po_sd_reads',2)
 results=[]
 for stars,hearts,mac,opp,minutes,seconds,round_ in ((0,20,96,96,3,0,1),(3,7,1,0,2,59,3),(1,0,0,95,0,1,2),(2,99,48,31,1,30,1)):
  until(p.symbols['hud'])
  values=dict(zip(fields[:-1],(stars,hearts,mac,opp,minutes,seconds,round_)))
  for name,value in values.items():put(core+offsets[name],value)
  score=bytes((1,2,3,4,5,6));put(core+offsets['score_digits'],score)
  until(p.symbols['po_crowd_frame_done'])
  expected=bytearray(source());cells=[(100,stars),(103,hearts//10 if hearts>=10 else 20),(104,hearts%10)]
  for i in range(6):
   cells += [(107+i,20+max(0,min(8,(mac+1)//2-i*8))),(114+i,20+max(0,min(8,(opp+1)//2-i*8)))]
  elapsed=180-minutes*60-seconds
  cells += [(122,10+elapsed//60),(124,10+elapsed%60//10),(125,10+elapsed%10)]
  for cell,tile in cells:glyph(expected,cell,tile)
  codes=spi(65536+p.var('po_ring_base',2),16*80)
  actual=b''.join(lookup[v-64] for v in codes)
  assert actual==expected,('live HUD pixels',values,[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:10])
  assert p.read(core+offsets['score_digits'],6)==score and p.read(core+offsets['round'],1)==bytes((round_,))
  assert p.var('po_sd_reads',2)==reads
  results.append(values)
 p.run(3);p.cmd(f'SCREENSHOT {O/"short-hud.png"}')
 baseline=scanout(baseline_dir);short=scanout(O)
 assert baseline['display_lines']==200 and short['display_lines']==192,(baseline,short)
 assert baseline['cycles']-short['cycles']==8*1820,(baseline,short)
 result=dict(passed=True,live_pixel_fixtures=results,internal_score_and_round_preserved=True,
             no_hud_sd_reads=True,baseline=baseline,short=short,scanout_cycles_saved=14560,
             scanout_ms_saved=14560/28636360*1000,net_user_time_note='Normal HSYNC/audio interrupts still run in the recovered interval.',
             elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
 (O/'short-hud-validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
finally:
 for command in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','SET_INPUT 0 0 2','EMU_SET frame_limiter 1'):p.cmd(command)
