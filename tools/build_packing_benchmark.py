"""Link an isolated AVR packing diagnostic with the release video/audio kernel."""
from pathlib import Path
import ast
import json
import re
import shutil
import struct
import subprocess
import sys
import zlib
from avr_tools import tool

R = Path(__file__).resolve().parents[1]
P = R/'default/crowd-playable'
O = R/'default/128k-avr-benchmark'
K = R.parents[1]/'kernel'
O.mkdir(exist_ok=True)
for source in P.iterdir():
    if source.suffix in ('.o', '.h', '.c'):
        shutil.copy2(source, O/source.name)
shutil.copytree(P/'PlayableMode', O/'PlayableMode', dirs_exist_ok=True)
(O/'PUNCHOUT.UZE').unlink(missing_ok=True)
s = (P/'Playable.c').read_text()
s = s[:s.index('int main(void){')]
s = s.replace('static PunchOutCore core;',
              'PunchOutCore core __attribute__((used,externally_visible));')
s += (R/'src/packing_benchmark.inc').read_text()
s = s.replace('mark_stack();SpiRamInitGetSize();',
              'mark_stack();__asm__ __volatile__(""::"g"(&core));SpiRamInitGetSize();')
(O/'Playable.c').write_text(s)
shutil.copy2(R/'src/packing_prefetch.inc',O/'packing_prefetch.inc')

# Same visible-line time as release. During the blank diagnostic raster,
# invalidate the complete shared scratch once per field as the active renderer
# does. Replace wait clocks, preserving the scanline schedule exactly.
v = (P/'PlayableMode/videoMode.s').read_text()
v = v.replace(' WAIT r19,1347\n', ''' ldi ZL,lo8(po_lines)
 ldi ZH,hi8(po_lines)
 clr r20
 ldi r19,56
.Lpacking_clear:
 .rept 8
 st Z+,r20
 .endr
 dec r19
 brne .Lpacking_clear
 WAIT r19,280
''', 1)
(O/'PlayableMode/videoMode.s').write_text(v)
m = ast.parse((R/'tools/build_playable.py').read_text())
node = next(n for n in m.body if isinstance(n,ast.Assign) and
            any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
flags = eval(compile(ast.Expression(node.value), 'flags', 'eval'))

def run(args):
    subprocess.run(args, check=True)

for source in (K/'uzeboxVideoEngineCore.s', O/'Playable.c'):
    f = flags[:-2]+['-x','assembler-with-cpp'] if source.suffix=='.s' else flags
    run([tool('avr-gcc'), *f, '-c', str(source), '-o', str(O/(source.stem+'.o'))])
run([tool('avr-gcc'), *flags[:-2], '-x','assembler-with-cpp','-c',
     str(R/'src/PackingDecode.s'),'-o',str(O/'PackingDecode.o')])
sources = [p for p in O.glob('*.o') if p.stem in (
    'uzeboxVideoEngineCore','uzeboxCore','uzeboxSoundEngineCore','uzeboxVideoEngine',
    'spiram','PlayableBootlib','PlayablePose','PlayablePublish','PlayableHud','CrowdBlend',
    'Playable','PlayableStorage','PlayableAudio','PlayableAudioControls','PackingDecode') or p.stem.startswith('PunchOut')]
run([tool('avr-gcc'), *flags,
     '-Wl,--defsym=po_window=po_lines+265,--defsym=po_palette=0x800100,--defsym=po_commands=0x800200,--defsym=po_crowd_front=po_storage+536,-Tdata=0x800590,--gc-sections,-Map='+str(O/'Playable.map'),
     *map(str,sources), '-o', str(O/'Playable.elf')])
nm = subprocess.check_output([tool('avr-nm'), '-n', '-S', str(O/'Playable.elf')], text=True)
(O/'symbols.txt').write_text(nm)
symbols = {l.split()[-1]:int(l.split()[0],16) for l in nm.splitlines() if l.split() and re.match(r'^[0-9a-fA-F]+$',l.split()[0])}
run([tool('avr-objcopy'), '-O','binary','-R','.eeprom',str(O/'Playable.elf'),str(O/'Playable.bin')])
binary = (O/'Playable.bin').read_bytes()
assert len(binary)<=61440
original = (P/'PUNCHOUT.UZE').read_bytes()
header = bytearray(original[:512])
struct.pack_into('<I',header,8,len(binary))
struct.pack_into('<I',header,334,zlib.crc32(binary))
(O/'PUNCHOUT.UZE').write_bytes(header+binary+bytes(61440-len(binary))+original[61952:])
report = dict(diagnostic_only=True, gameplay_not_executed=True,
              flash=len(binary), static_ram=symbols['__heap_start']-0x800100,
              warning='Diagnostic size is not a full-game integration budget.',
              blank_raster_scratch_invalidated=True)
(O/'budget.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
