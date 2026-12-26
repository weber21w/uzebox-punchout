#!/usr/bin/env python3
"""Build the actual memo Visit with unchanged command and source pinning."""
from pathlib import Path
from build_native_table_byte_avr import variant as previous,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]

def variant(source,call_prologues=False):
    source=previous(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    from generate_native_row_memo_runner import main as unused,rows,runner
    assembly=out/'NativeFightRowsMemo.s';assembly.write_text('#define PO_NativeReferee_Find PO_NativeActor_Find\\n#define PO_NativeReferee_Decode PO_NativeActor_Decode\\n#define PO_NativeReferee_Row PO_NativeActor_Row\\n#define PO_NativeMapperBatch_LineHigh PO_NativeFieldBatch_LineHigh\\n#include "NativeFightRowsMemoBase.inc"\\n')
    base=out/'NativeFightRowsMemoBase.inc';base.write_text(rows());bind(base)
    run_source=out/'NativeFightRowMemo.c';run_source.write_text(runner())
    protocol=out/'NativeRowMemoProtocol.c';protocol.write_text('#define PO_NativeRowMemoReference_Load PO_RowMemoUnusedCLoad\\n#define PO_NativeRowMemoReference_Begin PO_RowMemoUnusedCBegin\\n#include "NativeRowMemoProtocolReference.c"\\n')
    sources=[assembly if p.name=='NativeFightRowsClassReuse.s' else run_source if p.name=='NativeFightEvents.c' else p for p in sources]
    sources += [protocol,ROOT/'src/NativeRowMemoDirty.s',ROOT/'src/NativeRowMemoLoad.s',ROOT/'src/NativeRowMemoBegin.s']
    for name in ('NativeRowMemoProtocolReference.c','NativeRowMemoProtocol.h','NativeRowMemo.h','NativeFightRowMemo.h','NativeFightEvents.c','NativeFightRowsClassReuseBase.inc'):bind(ROOT/'src'/name)
    bind(ROOT/'tools/generate_native_row_memo_runner.py');bind(ROOT/'tools/build_native_row_memo_avr.py')
    compiler=subprocess.check_output''')
    source=source.replace('-u,PO_NativeFightEvents_Run','-u,PO_NativeFightRowMemo_Run,-u,PO_NativeRowMemoReference_Init')
    if call_prologues:
        old="'-mmcu=atmega644','-Os','-flto'"
        assert source.count(old)==1
        source=source.replace(old,"'-mmcu=atmega644','-Os','-mcall-prologues','-flto'")
    old="'-flto','-nostdlib',"
    assert source.count(old)==1
    source=source.replace(old,"'-flto','-nostdlib','-Wl,-Map,'+str(out/'rows.map'),")
    return source
if __name__=='__main__':
    import sys
    call_prologues='--call-prologues' in sys.argv
    if call_prologues:sys.argv.remove('--call-prologues')
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text(),call_prologues),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
