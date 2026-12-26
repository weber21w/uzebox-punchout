"""Recompile table-free runtime modules without regenerating SPI resources."""
import ast,re,subprocess,sys
from pathlib import Path
from avr_tools import tool

R=Path(__file__).resolve().parents[1];O=R/'default/playable';K=R.parents[1]/'kernel'
tree=ast.parse((R/'tools/build_playable.py').read_text())
node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
flags=eval(compile(ast.Expression(node.value),'flags','eval'))
assert len(sys.argv)>1,'Name the table-free PunchOut modules to rebuild'
for name in sys.argv[1:]:
    assert re.fullmatch(r'PunchOut\w+',name),name
    source=(R/'src'/f'{name}.c').read_text()
    assert 'PROGMEM' not in source,('Use the table-aware build for constants',name)
    source=re.sub(r'(po->ram|ram)\[([^\]]+)\]\s*=\s*([^;]+);',r'PO_PackedWrite(\1, \2, \3);',source)
    source=re.sub(r'(po->ram|ram)\[([^\]]+)\]',r'PO_PackedRead(\1, \2)',source)
    source=source.replace('memset(po->ram, 0, PO_RAM_SIZE)','memset(po->ram, 0, PO_PACKED_BYTES)')
    target=O/f'{name}.c';target.write_text('#include "PlayableStorage.h"\n'+source)
    subprocess.run([tool('avr-gcc'),*flags,'-c',str(target),'-o',str(target.with_suffix('.o'))],check=True)
    print('Recompiled',name,'with unchanged SPI table layout')
