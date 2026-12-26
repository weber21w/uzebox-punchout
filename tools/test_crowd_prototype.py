from pathlib import Path
import sys,json
R=Path(__file__).resolve().parents[1];P=R/('default/crowd-runtime-prepared-prototype' if '--prepared-rows' in sys.argv else 'default/crowd-runtime-full-prototype' if '--full-raster' in sys.argv else 'default/crowd-runtime-prototype');sys.path.insert(0,str(R/'tools'));from playable_probe import *
symbols.clear()
for line in (P/'symbols.txt').read_text().splitlines():
 s=line.split()
 if len(s) in (3,4):symbols[s[-1]]=int(s[0],16)&65535

def spi(a,n):return b''.join(bytes(cmd(f'READ_MEM SPIRAM {q} {min(128,a+n-q)}')['values']) for q in range(a,a+n,128))
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd('EMU_SET resident_bootloader 1');cmd(f'LOAD_ROM WAIT {P/"PUNCHOUT.UZE"}');run(120);cmd('SD_PRESET NORMAL');cmd('SET_INPUT 0 8 4');run(4);cmd('SET_INPUT 0 0 2');run(160)
assert not var('crowd_error') and var('po_enabled')
lines=json.loads((P/'build-report.json').read_text())['rendered_lines'];bank=var('po_scene_bank')
expected_palette=(P/'payload.bin').read_bytes()[0x9000:0x9300]
assert b"".join(read(a,256) for a in (0x100,0x200,0x300))==expected_palette
checked=0
seen={};last=var('crowd_presentations',2);previous_field=None;intervals=[]
for field in range(360):
 run(1);n=var('crowd_presentations',2)
 if n==last:continue
 if previous_field is not None:intervals.append(field-previous_field)
 previous_field=field
 last=n;pose=var('crowd_presented_pose');x=var('crowd_presented_x');index=pose*3+x;front=var('po_scene_offset',2)
 assert spi(bank*65536+front,lines*80)==(P/f'expected-{index}.bin').read_bytes(),('frame mismatch',pose,x,front)
 checked+=1
 seen[index]=dict(pose=pose,x=x,build_fields=var('crowd_presented_fields'),front=front)
 if len(seen)==6 and checked>=36:break
assert len(seen)==6,seen
assert spi(0x2600,6400)==(P/'payload.bin').read_bytes()[0x2600:0x2600+6400]
cache_checked=0
build=json.loads((P/'build-report.json').read_text())
if build['prepared_rows']:
 first=80//3;count=(82+build['width']+2)//3-first
 for index in range(6):
  frame=(P/f'expected-{index}.bin').read_bytes()
  expected=b''.join(frame[y*80+first:y*80+first+count] for y in range(48,80))
  assert spi(0xa000+index*32*count,len(expected))==expected,('cache mismatch',index)
  cache_checked+=len(expected)
cmd('SCANLINE_PROFILE ENABLE');run(4);rows=[]
for y in range(15,15+lines,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,15+lines-y)}')['rows']
print('rows',[(r['row'],r['valid'],r['line_cycles'],r['overrun']) for r in rows if not r['valid'] or r['line_cycles']!=1820 or r['overrun']],flush=True)
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');cmd('PAUSE');cmd(f'SCREENSHOT {P/"verified.png"}')
report=dict(passed=True,states=list(seen.values()),observed_presentation_intervals=intervals,presentations_checked=checked,pixels_checked=checked*240*lines,prepared_cache_bytes_checked=cache_checked,background_restored=True,palette_exact=True,scanline_cycles=1820,rendered_lines=lines,scope='Real AVR CPU composition and double-buffer display of two native poses at three packing alignments. Fixed codebook and two cropped poses; no fight simulation or complete fighter atlas. Full-raster mode measures display load, not integrated game speed.')
(P/'emulator-validation.json').write_text(json.dumps(report,indent=2));print(report)

