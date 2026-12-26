from pathlib import Path
import re, subprocess, json, os
R=Path(__file__).resolve().parents[1]
O=R/'default/playable'; O.mkdir(exist_ok=True)
from avr_tools import tool
from playable_table_source import TABLE_ARRAY, relocate
K=R.parents[1]/'kernel'
def run(a): subprocess.run(a,check=True)
flags=['-mmcu=atmega644','-DF_CPU=28636360UL','-Os','-std=gnu99','-fsigned-char','-ffunction-sections','-fdata-sections','-DPO_DIAGNOSTICS=0','-DVIDEO_MODE=1','-I'+str(R/'src'),'-I'+str(K)]
sources=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
objs=[];records=[]
# Table extraction uses original layouts, including on incremental rebuilds.
for p in (R/'src').glob('*.h'):(O/p.name).write_text(p.read_text())
for p in sources:
 s=p.read_text(); arrays=list(TABLE_ARRAY.finditer(s))
 if 'PROGMEM' in TABLE_ARRAY.sub('',s): raise Exception('Unparsed array '+p.name)
 for m in arrays:
  name=m[2]; new=p.stem+'_'+name
  s=re.sub(r'\b'+name+r'\b',new,s)
  records.append((p.name,name,new,m[1]))
 s=s.replace('PROGMEM','__attribute__((section(".po_tables"),used))')
 q=O/p.name; q.write_text(s); obj=q.with_suffix('.o');objs.append(str(obj))
 run([tool('avr-gcc'),*flags,'-c',str(q),'-o',str(obj)])
(O/'tables.ld').write_text('SECTIONS { .po_tables 0x100 : { *(.po_tables) } /DISCARD/ : { *(*) } }')
run([tool('avr-ld'),'-m','avr5','-T',str(O/'tables.ld'),*objs,'-o',str(O/'tables.elf')])
run([tool('avr-objcopy'),'-O','binary',str(O/'tables.elf'),str(O/'tables.bin')])
syms={}
for l in subprocess.check_output([tool('avr-nm'),'-S',str(O/'tables.elf')],text=True).splitlines():
 a=l.split()
 if len(a)==4:syms[a[3]]=(int(a[0],16),int(a[1],16))
blob=bytes(256)+(O/'tables.bin').read_bytes()
print('Relocated fight tables:',len(blob),'bytes',flush=True)
(O/'table_records.json').write_text(json.dumps(dict(symbols=syms,records=records),indent=2))
# Keep source authoritative: deterministic build copies relocate table access.
for p in sources:
 (O/p.name).write_text(relocate(p, syms))
# Copy headers so Core picks up the packed physical allocation.
for p in (R/'src').glob('*.h'):
 s=p.read_text()
 if p.name=='PunchOutCore.h':s=s.replace('u8 ram[PO_RAM_SIZE];','u8 ram[PO_PACKED_BYTES];')
 (O/p.name).write_text(s)
