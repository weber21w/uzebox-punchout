"""Check the shared palette in the isolated playable 256-KiB renderer."""
from pathlib import Path
import hashlib,json
import playable_probe as p
O=Path(__file__).resolve().parents[1]/'default/crowd-playable'
p.O=O;p.symbols.clear()
for line in (O/'symbols.txt').read_text().splitlines():
    a=line.split()
    if len(a) in (3,4):p.symbols[a[-1]]=int(a[0],16)&65535
from playable_probe import *
report=json.loads((O/'ring-spi-report.json').read_text());lookup=report['lookup']
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0')
cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}')
for _ in range(6):run(200)
assert var('po_scene')==14,state()
cmd('SET_INPUT 0 4 4');run(4);cmd('SET_INPUT 0 0 2');run(300)
assert not var('po_error') and var('po_enabled') and not var('po_loading'),state()
ring=var('po_ring_base',2)+65536
codes=b''.join(bytes(cmd(f'READ_MEM SPIRAM {ring+i} {min(128,6400-i)}')['values']) for i in range(0,6400,128))
assert min(codes)>=64,('Unbiased HUD glyph',min(codes))
base=var('po_ring_palette')*256;storage=symbols['po_storage']
assert (storage&255)<=64
shadow=read(storage+552,36);body_colors=read(storage+588,6)
for hi in range(6):
    assert read(256+16*hi,6)==bytes([body_colors[hi]])*6
raw=(O/'ring-spi-00.bin').read_bytes()
ring_colors={c for v in raw[:6400] for c in lookup[v]}|set(report['hud_colors'][:4])
fixed=[i for i,t in enumerate(lookup) if set(t)<=ring_colors]
for i in fixed:
    t=lookup[i]
    index=64+i
    if (index>>4)<6 and (index&15)<6:
        third=shadow[(index>>4)*6+(index&15)]
    else:third=read(256+index,1)[0]
    assert [read(base+index,1)[0],read(base-256+index,1)[0],third]==t,(i,t)
cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
bad=[r for r in rows if not r['valid'] or r['line_cycles']!=1820 or r['overrun']]
assert not bad,[(r['row'],r['line_cycles']) for r in bad]
cmd(f'SCREENSHOT {O/"palette-live.png"}')
cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
validation=dict(passed=True,palette_entries_checked=len(fixed),body_byte_codes_checked=36,
    scanlines=len(rows),scanline_cycles=1820,sram_palette_storage_reused=True,
    linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest(),
    hud_triplet_codes_checked=len(codes),scope='Shared palette, live HUD glyphs and normal fighting raster; separate crowd test verifies overlap.')
(O/'palette-validation.json').write_text(json.dumps(validation,indent=2));print(validation)
