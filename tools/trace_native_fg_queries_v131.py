#!/usr/bin/env python3
"""Observe actual checked partial-producer FG queries without changing AVR."""
from pathlib import Path
import test_native_streaming_foreground_v126 as streaming

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    old = '    def put(n,v,size=1):'
    change(old, '    fg_queries=[];fg_pending=None;fg_decode=None\n' + old)
    old = '        nonlocal clock,peak,fault_seen\n'
    change(old, old + '        nonlocal fg_queries,fg_pending,fg_decode\n        fg_queries=[];fg_pending=None;fg_decode=None\n')
    old = '            nonlocal last_instruction,sparse_seen\n'
    change(old, old + '''            nonlocal fg_pending,fg_decode
            if collect:
                sp=mm[0x5d]|mm[0x5e]<<8
                if fg_decode is not None and pc==fg_decode['return_pc'] and sp==fg_decode['sp']+2:
                    assert fg_pending is not None
                    fg_pending['decode_clocks']=t-fg_decode['start']
                    fg_decode=None
                if fg_pending is not None and pc==fg_pending['return_pc'] and sp==fg_pending['sp']+2:
                    q=fg_pending
                    q.update(return_mask=r[24],index_error=mm[q['index']+21],clocks=t-q['start'],
                             payload_reads=len(bus.reads)-q['reads_at_entry'],
                             payload_writes=len(bus.stores)-q['writes_at_entry'],
                             result=bytes(mm[q['output']:q['output']+24]).hex())
                    if q['return_mask']:
                        assert 'raw_vector' in q and 'decode_clocks' in q
                        assert q['index_error']==0
                    for item in ('return_pc','sp','start','index','output','reads_at_entry','writes_at_entry'):
                        del q[item]
                    fg_queries.append(q);fg_pending=None
                if pc==symbols['PO_NativeForegroundVector_Find']:
                    assert fg_pending is None
                    at=r[22]|r[23]<<8;n=r[20]|r[21]<<8;idx=r[24]|r[25]<<8
                    fg_pending=dict(return_pc=((mm[sp+1]<<8)|mm[sp+2])*2,sp=sp,start=t,index=idx,
                                    output=r[18]|r[19]<<8,key=bytes(mm[at:at+n]).hex(),
                                    index_namespace=bytes(mm[idx:idx+20]).hex(),
                                    generation=bytes(mm[REUSE+6:REUSE+8]).hex(),
                                    reads_at_entry=len(bus.reads),writes_at_entry=len(bus.stores))
                if fg_pending is not None and pc==symbols['PO_NativeForegroundFixed_Decode']:
                    assert fg_decode is None
                    at=r[20]|r[21]<<8;n=r[18]
                    fg_pending['raw_vector']=bytes(mm[at:at+n]).hex()
                    fg_decode=dict(return_pc=((mm[sp+1]<<8)|mm[sp+2])*2,sp=sp,start=t)
''')
    old = '        clock+=cost+32;assert final[1]==0'
    change(old, "        assert fg_pending is None and fg_decode is None,(name,'unfinished FG trace')\n" + old)
    old = 'result=dict(actual_streamed_foreground_rows=len(fg_observed),'
    change(old, 'result=dict(foreground_queries=fg_queries,actual_streamed_foreground_rows=len(fg_observed),')
    old = "\n    bind(ROOT/'tools/test_native_streaming_foreground_v126.py')"
    change(old, old + "\n    bind(ROOT/'tools/trace_native_fg_queries_v131.py')")
    old = 'streamed_foreground_results_observed=True,'
    change(old, 'actual_foreground_query_keys_payloads_and_clocks_observed=True,AVR_code_unchanged=True,cache_implemented=False,' + old)
    return source


def main():
    def compile_trace(source, filename, mode, *args, **kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            source = variant(source)
        return compile(source, filename, mode, *args, **kwargs)
    streaming.compile = compile_trace
    try:
        streaming.main()
    finally:
        del streaming.compile


if __name__ == '__main__':
    main()
