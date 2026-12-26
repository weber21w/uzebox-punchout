"""Verify the compact fade palette reconstructs every original lookup byte."""
import hashlib,json,time
from playable_probe import *
from fade_assets import fade_data
try:
 for c in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','EMU_SET frame_limiter 0'):cmd(c)
 cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
 cmd(f'WRITE_MEM SRAM {symbols["po_next"]&4095} 39')
 cmd('SET_INPUT 0 8 4');run(4);cmd('SET_INPUT 0 0 2');run(120)
 assert var('po_scene')==39,state()
 cmd('SET_INPUT 0 8 4');cmd(f'RUN_TO {symbols["po_fade_map_ready"]//2}')
 until=time.monotonic()+90
 while not cmd('GET_STATE')['paused']:
  assert time.monotonic()<until,'fade breakpoint';time.sleep(.01)
 actual=read(symbols['core']+496,320);assert actual==fade_data()
 report=dict(passed=True,original_lookup_bytes=320,stored_color_bytes=64,elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
 (O/'fade-map-validation.json').write_text(json.dumps(report,indent=2));print(report)
finally:
 for c in ('PAUSE','BREAK CLEAR ALL','SET_INPUT 0 0 2','EMU_SET frame_limiter 1'):cmd(c)
