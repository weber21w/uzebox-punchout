#!/usr/bin/env python3
"""Verify exact field class reuse while executing complete real-SPI preparation."""
from pathlib import Path
from test_native_admission_stream_avr import variant as previous
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous(source)
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('    markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];bus_traffic=Counter()',
    '''    reuse_ret=symbols['PO_NativeFightRows_ClassReuse']
    while program[reuse_ret][0]!='ret':reuse_ret+=program[reuse_ret][2]
    class_rows=[];class_pending=None
    markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];bus_traffic=Counter()''')
    replace('nonlocal clock,maximum_stack,fault_seen,markers,profile,before_consume,foreground_stores,bus_traffic,semantic_rows',
            'nonlocal clock,maximum_stack,fault_seen,markers,profile,before_consume,foreground_stores,bus_traffic,semantic_rows,class_rows,class_pending')
    replace('            markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[]',
            '            markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];class_rows=[];class_pending=None')
    replace('            nonlocal before_consume,foreground_stores,semantic_rows',
            '            nonlocal before_consume,foreground_stores,semantic_rows,class_pending')
    replace("            if name!='PO_NativeFightEvents_Run':return",'''            if name!='PO_NativeFightEvents_Run':return
            if pc==symbols['PO_NativeFightRows_ClassReuse']:
                frame=registers[28]|registers[29]<<8
                assert (registers[6]|registers[7]<<8)==WORK and registers[13]==1
                y=memory[frame+38];viewport=memory[frame+1];high=registers[24]
                expected=bool(y&7 and viewport==memory[frame+36] and high==memory[frame+35])
                class_pending=(frame,y,viewport,high,expected,bytes(memory[frame+29:frame+35]),bytes(memory[WORK+341:WORK+348]))
            if pc==reuse_ret:
                frame,y,viewport,high,expected,classes,key=class_pending
                assert registers[24]==expected and memory[frame+36]==viewport and memory[frame+35]==high
                assert memory[frame+29:frame+35]==classes
                want=key[:4]+bytes((y&7,))+key[5:] if expected else key
                assert memory[WORK+341:WORK+348]==want
                class_rows.append((y,expected));class_pending=None
            if class_rows and class_rows[-1][1] and pc in (symbols['PO_NativeFightGlyph_MemoProbe'],symbols['PO_NativeGlyph_LineStateExtended'],symbols['PO_NativeRow_Key']):
                raise AssertionError('A reused row repeated actor classification/key work')''')
    replace("            assert ok,(match,tired,warm,'Prepare',mem[PLAN:PLAN+13].hex(),mem[INDEX:INDEX+22].hex())",
    '''            assert ok,(match,tired,warm,'Prepare',mem[PLAN:PLAN+13].hex(),mem[INDEX:INDEX+22].hex())
            assert [y for y,reused in class_rows]==list(range(80,224)) and class_pending is None
            assert sum(reused for y,reused in class_rows)<=126''')
    replace('warm=warm,buffer=buffer,wide=wide,capacity=args.capacity,begin_clocks=',
            'warm=warm,buffer=buffer,wide=wide,capacity=args.capacity,class_rows_reused=sum(reused for y,reused in class_rows),begin_clocks=')
    replace('    for path,digest in bindings.items():assert',
            "    bind(ROOT/'tools/test_native_class_stream_avr.py')\n    for path,digest in bindings.items():assert")
    replace('fields=len(field_cases),matching_rows=',
            'exact_class_reuse_predicate_observed=True,no_classification_or_key_build_on_reuse=True,fields=len(field_cases),matching_rows=')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
