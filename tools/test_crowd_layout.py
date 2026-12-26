"""Check fixed-layout acceptance, real linker rejection, and every fight bank."""
from pathlib import Path
import hashlib,json,os,struct,subprocess
from avr_tools import tool
from crowd_layout import validate_link,validate_fight
R=Path(__file__).resolve().parents[1]
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
B=R/'build/linked-layout-20261101/fixtures';B.mkdir(parents=True,exist_ok=True)
symbols={};sizes={}
for line in (O/'symbols.txt').read_text().splitlines():
 p=line.split()
 if len(p) in (3,4):
  symbols[p[-1]]=int(p[0],16)
  if len(p)==4:sizes[p[-1]]=int(p[1],16)
layout=validate_link(symbols,sizes['po_storage'])
def rejected(action):
 try:action()
 except ValueError:return
 raise AssertionError('Invalid layout was accepted')
accepted=0
for offset in range(256):
 trial=dict(symbols);trial['po_storage']=(symbols['po_storage']&~255)+offset
 trial['po_ring_lookup']=(trial['po_storage']+255)&0xffff00
 trial['po_crowd_front']=trial['po_storage']+536
 # The original runtime guard's exact acceptance criterion.
 if 32<=offset<=64:validate_link(trial,sizes['po_storage']);accepted+=1
 else:rejected(lambda:validate_link(trial,sizes['po_storage']))
for name in ('po_ring_lookup','po_palette','po_commands','po_crowd_front','po_window'):
 trial=dict(symbols);trial[name]+=1
 rejected(lambda:validate_link(trial,sizes['po_storage']))
rejected(lambda:validate_link(symbols,619))
resources=[];invalid=0
for match in range(14):
 pf=(O/f'PF{match:02}.DAT').read_bytes();resources.append(validate_fight(match,pf))
 ring,common=struct.unpack_from('<II',pf,40)
 mutations=[(40,'<I',ring-65536),(44,'<I',common-65536),
            (40,'<I',ring+65536),(44,'<I',common+65536),
            (44,'<I',common+1),(ring-32768+2,'<H',29),(4,'<I',len(pf)-512)]
 for offset,fmt,value in mutations:
  bad=bytearray(pf);struct.pack_into(fmt,bad,offset,value)
  rejected(lambda:validate_fight(match,bad));invalid+=1
 bad=bytearray(pf);bad[:4]=b'BAD!'
 rejected(lambda:validate_fight(match,bad));invalid+=1

# Exercise the actual linker script, not only the Python checker.
fixtures=[]
for offset,change,message in [
 (0,None,'Crowd scratch requires'),(31,None,'Crowd scratch requires'),
 (32,None,None),(64,None,None),(65,None,'Crowd scratch requires'),
 (255,None,'Crowd scratch requires'),
 (32,('po_palette','0x800101'),'Fixed raster'),
 (32,('po_commands','0x800201'),'Fixed raster'),
 (32,('po_crowd_front','po_storage+537'),'Crowd front-buffer'),
 (32,('po_window','po_lines+266'),'Resident inflater')]:
 name=f'offset-{offset}-'+(change[0] if change else 'normal')
 source=B/(name+'.s');obj=source.with_suffix('.o');elf=source.with_suffix('.elf')
 source.write_text('.section .text\n.global main\nmain: ret\n.section .bss\n'+
  (f'.space {offset}\n' if offset else '')+'.global po_storage\npo_storage: .space 620\n.global po_lines\npo_lines: .space 448\n')
 subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-x','assembler-with-cpp','-c',str(source),'-o',str(obj)],check=True,capture_output=True)
 aliases=dict(po_palette='0x800100',po_commands='0x800200',po_crowd_front='po_storage+536',po_window='po_lines+265')
 if change:aliases[change[0]]=change[1]
 flags='-Wl,--entry=main,--section-start=.bss=0x800600,'+','.join('--defsym='+k+'='+v for k,v in aliases.items())
 result=subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostartfiles','-nostdlib',flags,'-Wl,-T,'+str(R/'src/crowd_layout.ld'),str(obj),'-o',str(elf)],text=True,capture_output=True)
 if message:assert result.returncode and message in result.stderr,(name,result.stderr)
 else:assert result.returncode==0,(name,result.stderr)
 fixtures.append(dict(name=name,rejected=bool(message)))
report=dict(passed=True,layout=layout,accepted_offsets=accepted,rejected_offsets=256-accepted,
 malformed_aliases_rejected=6,resources=resources,malformed_resources_rejected=invalid,linker_fixtures=fixtures,
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'link-layout-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
