"""Recompile Core with the existing, unchanged SPI table relocation layout."""
from pathlib import Path
import ast,hashlib,json,re,subprocess,sys
from avr_tools import tool

R=Path(__file__).resolve().parents[1];O=R/'default/playable';K=R.parents[1]/'kernel'
syms=json.loads((O/'table_records.json').read_text())['symbols']
pat=re.compile(r'(?:static\s+)?const\s+(\w+)\s+(\w+)\s*((?:\[[^\]]*\])+)[ \t]+PROGMEM\s*=\s*(?:\{.*?\}|"[^"]*");',re.S)
source=(R/'src/PunchOutCore.c').read_text()
tables=bytes(256)+(O/'tables.bin').read_bytes()
def flatten(value):
    return [n for child in value for n in flatten(child)] if isinstance(value,list) else [value]
for match in pat.finditer(source):
    assert match[1] in ('u8','uint8_t'),'Use the full table build for another constant type'
    address,size=syms['PunchOutCore_'+match[2]]
    values=ast.literal_eval(match[0].split('=',1)[1].strip().rstrip(';').replace('{','[').replace('}',']'))
    data=bytes(flatten(values))
    assert len(data)==size and data==tables[address:address+size],('SPI constants changed; regenerate all tables',match[2])
if '--check-only' in sys.argv:
    print('PASS unchanged Core SPI constants');raise SystemExit(0)
def replace(m):
    address,size=syms['PunchOutCore_'+m[2]]
    shape=m[3] if m[3]!='[]' else '['+str(size)+'/sizeof('+m[1]+')]'
    return '#define '+m[2]+' (*(const '+m[1]+' (*)'+shape+')'+hex(address)+')'
packed=pat.sub(replace,source)
packed=packed.replace('pgm_read_byte(','PO_TableByte(').replace('pgm_read_word(','PO_TableWord(').replace('memcpy_P(','PO_TableCopy(')
packed=re.sub(r'(po->ram|ram)\[([^\]]+)\]\s*=\s*([^;]+);',r'PO_PackedWrite(\1, \2, \3);',packed)
packed=re.sub(r'(po->ram|ram)\[([^\]]+)\]',r'PO_PackedRead(\1, \2)',packed)
packed=packed.replace('memset(po->ram, 0, PO_RAM_SIZE)','memset(po->ram, 0, PO_PACKED_BYTES)')
(O/'PunchOutCore.c').write_text('#include "PlayableStorage.h"\n'+packed)
tree=ast.parse((R/'tools/build_playable.py').read_text())
node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
flags=eval(compile(ast.Expression(node.value),'flags','eval'))
subprocess.run([tool('avr-gcc'),*flags,'-c',str(O/'PunchOutCore.c'),'-o',str(O/'PunchOutCore.o')],check=True)
print(json.dumps(dict(source_sha256=hashlib.sha256(source.encode()).hexdigest(),
    object_sha256=hashlib.sha256((O/'PunchOutCore.o').read_bytes()).hexdigest(),spi_table_layout_reused=True)))
