#!/usr/bin/env python3
"""Run the existing full live proof with the explicit grouped-cache ABI."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    base=ROOT/'tools/test_native_immutable_renderer.py';source=base.read_text()
    source=source.replace('(STREAM,26)','(STREAM,28)').replace('STREAM+26','STREAM+28')
    before="dispatch_names=('PO_NativeRowLookup_Find'";assert source.count(before)==1
    source=source.replace(before,"dispatch_names=('PO_NativeIndependent_Group','PO_NativeIndependent_CachedFind','PO_NativeIndependent_CachedDecode','PO_NativeRowLookup_Find'")
    before='stages={};observed=[];profile=Counter();dispatch=Counter();peak=0;';assert source.count(before)==1
    source=source.replace(before,'stages={};observed=[];profile=Counter();dispatch=Counter();metadata_read_positions=[];peak=0;')
    before='        def write(at,v,t):bus.write(at,v,origin+t);inject()';assert source.count(before)==1
    source=source.replace(before,'''        read_origin=len(bus.reads)
        def write(at,v,t):
            previous_reads=len(bus.reads);bus.write(at,v,origin+t)
            if collect and len(bus.reads)>previous_reads:
                metadata=layout['native_row_lookup']['segments'][0]
                if metadata['address']<=bus.reads[-1]<metadata['address']+metadata['bytes']:
                    metadata_read_positions.append(len(bus.reads)-read_origin)
            inject()''')
    before='stages={};observed=[];profile=Counter();dispatch=Counter()\n                ok,cost=';assert source.count(before)==1
    source=source.replace(before,'stages={};observed=[];profile=Counter();dispatch=Counter();metadata_read_positions=[]\n                ok,cost=')
    before="                case['dispatch_counts']=dict(dispatch)";assert source.count(before)==1
    source=source.replace(before,before+"\n                case['metadata_fault_positions']=([metadata_read_positions[0],metadata_read_positions[len(metadata_read_positions)//2],metadata_read_positions[-1]] if metadata_read_positions else [])")
    before='                for position in (1,16,128):';assert source.count(before)==1
    source=source.replace(before,"                for position in sorted(set((1,16,128,*((field_cases[-1]['metadata_fault_positions']) if io=='read' else ())))):")
    before="        for event in ('epoch','close','owner'):\n            restore(*ready);fault=('write',17,event);";assert source.count(before)==1
    source=source.replace(before,"        for event in ('epoch','close','owner'):\n            restore(*ready);fault=('read',field_cases[-1]['metadata_fault_positions'][1],event);")
    before='    for path in (Path(__file__),';assert source.count(before)==1
    source=source.replace(before,"    bind(ROOT/'tools/test_native_grouped_renderer.py')\n"+before)
    before='live_foreground_SRAM_production_executed=True,';assert source.count(before)==1
    source=source.replace(before,before+'grouped_cache_integrated=True,grouped_cache_bytes=140,owned_batch_bytes=250,maximum_emit_capacity=90,')
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
if __name__=='__main__':main()
