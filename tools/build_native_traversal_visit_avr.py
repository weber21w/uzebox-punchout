#!/usr/bin/env python3
"""Build both real field visitors and a private SPI staging test callback."""
from pathlib import Path
from test_native_traversal_fight_rows_avr import variant as rows_variant,FONT,EDGE,REFEREE

ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=rows_variant(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    compiler=subprocess.check_output', '''    reference=out/'reference_visit.c'
    reference.write_text('#define PO_NativeFightRows_ContinueBuild PO_NativeFightRows_TraversalBuild\\n#define PO_NativeFightRows_Visit PO_FieldReferenceVisit\\n#include "'+str(ROOT/'src/NativeFightTraversal.c')+'"\\n')
    callback=out/'visitor.c'
    callback.write_text('''+repr('''#include <stddef.h>
#include "NativeFightTraversal.h"
extern volatile u8 po_epoch,po_native_prepare_open;
extern void SpiRamReadInto(u8,u16,void*,u16);
extern void PO_NativeSourceWrite(u8,u16,const u8*,u8);
typedef struct {u32 foreground,staging;u8 rows,fault_y,fault_phase,fault_event;} Context;
_Static_assert(sizeof(Context)==12 && offsetof(Context,rows)==8,"visitor context ABI");
u8 PO_FieldTest_Visitor(void *opaque,u8 y,u8 phase,PO_NativeDirectRow *row){
 Context *s=opaque;
 if(y==s->fault_y && phase==s->fault_phase){
  if(s->fault_event==1)++po_epoch;
  else if(s->fault_event==2)po_native_prepare_open=0;
  else if(s->fault_event==3)return 0;
 }
 u8 raw[9];u16 index=y-80;
 if(!phase){
  u32 at=s->foreground+index*3;SpiRamReadInto(at>>16,at,raw,3);
  row->id=raw[0]|((u16)raw[1]<<8);row->x=raw[2];return 1;
 }
 if(row->id>=32768)return 0;
 raw[0]=row->id;raw[1]=row->id>>8;
 raw[2]=row->a;raw[3]=row->a>>8;raw[4]=row->b;raw[5]=row->b>>8;
 raw[6]=row->x;raw[7]=row->ax;raw[8]=row->bx;
 u32 at=s->staging+index*9;PO_NativeSourceWrite(at>>16,at,raw,9);
 ++s->rows;return 1;
}
''')+''')
    sources += [ROOT/'src/NativeFightTraversal.c',ROOT/'src/NativeSourceWrite22.s',reference,callback]
    compiler=subprocess.check_output''')
    replace('-u,PO_TableReset','-u,PO_TableReset,-u,PO_NativeFightRows_Visit,-u,PO_FieldReferenceVisit,-u,PO_FieldTest_Visitor')
    replace('    program,symbols=load(elf);', '''    for path in (elf,binary,reference,callback,stub,Path(__file__),ROOT/'tools/build_native_traversal_visit_avr.py',ROOT/'tools/test_native_traversal_fight_rows_avr.py',ROOT/'src/NativeFightRowsTraversalBase.inc',ROOT/'src/NativeFightTraversal.h'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    (out/'validation.json').write_text(json.dumps(dict(passed=True,build_only=True,runtime_verified=False,
        ship_eligible=False,compiler=compiler,source_bindings=bindings),indent=2)+'\\n')
    print('BUILT field visitors',compiler,flush=True)
    return
    program,symbols=load(elf);''')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
         dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
