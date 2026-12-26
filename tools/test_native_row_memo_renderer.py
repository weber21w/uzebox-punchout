#!/usr/bin/env python3
"""Execute memo renderer, exact rows/C commands and explicit source eviction."""
from pathlib import Path
from test_native_event_stream_avr import variant as previous
ROOT=Path(__file__).resolve().parents[1]

def variant(source):
    source=previous(source)
    def change(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    source=source.replace('PO_NativeFightEvents_Run','PO_NativeFightRowMemo_Run')
    change('INDEX,JOB,CACHEWORK=0x6a0,0x7d0,0x200','INDEX,JOB,CACHEWORK,MEMO=0x6a0,0x7d0,0x200,0x3c0')
    change('spans=((CACHEWORK,448),(INDEX,22),(JOB,21)','spans=((MEMO,32),(CACHEWORK,448),(INDEX,22),(JOB,23)')
    change("image=bytearray(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin'))", "image=bytearray(bind(ROOT/f'build/native-row-memo-allocated-v104/fight-{match:02}.bin'))")
    change("        blank=int.from_bytes(mem[READER+18:READER+20],'little')", '''        count=int.from_bytes(mem[RECORDS+10:RECORDS+12],'little')
        assert call('PO_NativeRowMemoReference_Init',{24:MEMO&255,25:MEMO>>8,22:match,20:7,21:0,18:count&255,19:count>>8})[0]
        blank=int.from_bytes(mem[READER+18:READER+20],'little')''')
    change('        for warm in (False,True):', '''        for iteration in range(3):
            warm=bool(iteration);evicted=iteration==2
            if evicted:
                for region in layout['regions']:
                    if region['name'] in ('native_source_tags','native_source_tags_back'):
                        at=region['address'];bus.image[at:at+region['bytes']]=b'\\xff'*region['bytes']
                    if region['name'] in ('native_expanded_sources','native_expanded_sources_back'):
                        at=region['address'];bus.image[at:at+region['bytes']]=b'\\xa5'*region['bytes']''')
    change("mem[JOB:JOB+21]=struct.pack('<8H5B'", "mem[JOB:JOB+23]=struct.pack('<8H5BH'")
    change("case['top'],case['tired'],buffer,64 if wide else 48,wide)", "case['top'],case['tired'],buffer,64 if wide else 48,wide,MEMO)")
    change('foreground_stores=list(bus.stores[store_start:])', '''foreground_stores=list(bus.stores[store_start:])
                base=int.from_bytes(memory[MEMO:MEMO+4],'little')
                foreground_stores=[(at,v) for at,v in foreground_stores if not base<=at<base+2240]''')
    change('            assert bytes(bus.image)==candidate_image,(match,tired,warm,\'command/cache difference\')', '''            base=int.from_bytes(candidate_mem[MEMO:MEMO+4],'little')
            assert bytes(bus.image[:base])==candidate_image[:base] and bytes(bus.image[base+2240:])==candidate_image[base+2240:],(match,tired,warm,'command/cache difference')
            assert candidate_image[base:base+5]==b'RM01\\1' and candidate_mem[MEMO+11]==2 and candidate_mem[MEMO+13]==144
            for i in range(144):
                raw=bytearray(candidate_image[base+512+i*12:base+524+i*12]);crc=(80+i)^167
                for byte in raw[:11]:crc^=byte
                assert raw[11]==crc
                raw[2:4]=bytes(2)
                assert bytes(raw[:2]+raw[4:11])==expected[i*9:i*9+9]''')
    change("artifact=args.output/f'c{number:02}-w{int(warm)}.commands'", "artifact=args.output/f'c{number:02}-i{iteration}.commands'")
    change('warm=warm,buffer=buffer,wide=wide,capacity=args.capacity,begin_clocks=', 'warm=warm,evicted=evicted,memo_loads=len(memo_loads),memo_stores=len(memo_stores),buffer=buffer,wide=wide,capacity=args.capacity,begin_clocks=')
    change('    markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];bus_traffic=Counter()', '    memo_loads=[];memo_stores=[]\n    markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];bus_traffic=Counter()')
    change('nonlocal clock,maximum_stack,fault_seen,markers,profile,before_consume,foreground_stores,bus_traffic,semantic_rows', 'nonlocal clock,maximum_stack,fault_seen,markers,profile,before_consume,foreground_stores,bus_traffic,semantic_rows,memo_loads,memo_stores')
    change('markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[]\n', 'markers={};profile=Counter();before_consume=None;foreground_stores=[];semantic_rows=[];memo_loads=[];memo_stores=[]\n')
    change("            if name!='PO_NativeFightRowMemo_Run':return", '''            if name!='PO_NativeFightRowMemo_Run':return
            if pc==symbols['PO_NativeRowMemoReference_Load']:memo_loads.append(registers[22])
            if pc==symbols['PO_NativeRowMemoReference_Store']:memo_stores.append(registers[22])''')
    change("            assert ok,(match,tired,warm,'Prepare',mem[PLAN:PLAN+13].hex(),mem[INDEX:INDEX+22].hex())", '''            assert ok,(match,tired,warm,'Prepare',mem[PLAN:PLAN+13].hex(),mem[INDEX:INDEX+22].hex(),mem[MEMO:MEMO+32].hex())
            assert memo_loads==list(range(80,224))
            assert memo_stores==([] if warm else list(range(80,224)))''')
    change('    for path,digest in bindings.items():assert', "    bind(ROOT/'tools/test_native_row_memo_renderer.py')\n    for path,digest in bindings.items():assert")
    change('fields=len(field_cases),matching_rows=', 'semantic_memo_renderer_executed=True,semantic_hits_still_use_original_checked_command_Push=True,explicit_source_tag_and_pixel_eviction_executed=True,fields=len(field_cases),matching_rows=')
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
