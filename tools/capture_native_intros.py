"""Capture native entrance state into the workspace prototype cache."""
from pathlib import Path
import inspect, sys
import native_intro_prototype as prototype

ci = prototype.ci
source = inspect.getsource(ci.capture)
source = source.replace("path=O/f'{match:02}.bin'", "path=P/f'{match:02}.bin'")
source = source.replace('raw=render(m)',
    'raw=bytes(m.ppu[0x2000:0x2800])+bytes(m[0x200:0x300])+'
    'bytes(m[0x480:0x4a0])+bytes(m[a] for a in REGS)')
source = source[:source.index(' thumbs=[]')]+' return data\n'
environment = dict(ci.__dict__, P=prototype.P, REGS=prototype.REGS)
exec(source, environment)
for match in map(int, sys.argv[1:] or range(14)):
    data = environment['capture'](match)
    print(match, len(data['frames'])-1, data['duration'], flush=True)
