#!/usr/bin/env python3
"""Execute real CF01 paired miss/hit fields, canonical C commands and publication."""
from pathlib import Path
from test_native_paired_renderer import variant as previous
ROOT=Path(__file__).resolve().parents[1]
def variant(source):
    source=previous(source)
    def change(old,new):
        nonlocal source
        assert source.count(old)==1,(old,source.count(old));source=source.replace(old,new)
    source=source.replace('PO_NativeFightEvents_Run','PO_NativeFieldReuse_Run')
    change("('PO_NativeDirectCommands_Finish' if fault[4]=='finish' else 'PO_NativeDirectCommands_Begin')", "('PO_NativeFieldReuseReference_Commit' if fault[4]=='cf_commit' else ('PO_NativeDirectCommands_Finish' if fault[4]=='finish' else 'PO_NativeDirectCommands_Begin'))")
    change("'PO_NativeDirectCommands_Begin','PO_NativeDirectCommands_Finish'):", "'PO_NativeDirectCommands_Begin','PO_NativeDirectCommands_Finish','PO_NativeFieldReuseReference_Prepare','PO_NativeFieldReuseReference_Commit'):")
    change('store_count=len(bus.stores)', 'store_count=len(bus.stores);front_read_count=len(bus.reads)')
    change('assert len(bus.stores)==store_count and', 'assert len(bus.reads)==front_read_count and len(bus.stores)==store_count and')
    source=source.replace("build/native-referee-ready-allocated-v75/fight-", "build/native-field-reuse-allocated-v106/fight-")
    change('INDEX,JOB,CACHEWORK=0x6a0,0x7d0,0x200','INDEX,JOB,CACHEWORK,REUSE=0x6a0,0x7d0,0x200,0x7f0')
    change('(JOB,21)','(JOB,23),(REUSE,12)')
    change("        pair_layout=layout['native_source_pair']", """        assert call('PO_NativeFieldReuseReference_Init',{24:REUSE&255,25:REUSE>>8,22:match,20:7,21:0})[0]
        cfbase=layout['native_field_reuse']['address'];retained={}
        pair_layout=layout['native_source_pair']""")
    change('        for iteration in range(4):','        for iteration in range(4):\n            cached=iteration>=2')
    change("            mem[JOB:JOB+21]=struct.pack('<8H5B'", "            mem[JOB:JOB+23]=struct.pack('<8H5BH'")
    change("case['top'],case['tired'],buffer,64 if wide else 48,wide)", "case['top'],case['tired'],buffer,64 if wide else 48,wide,REUSE)")
    change("            ok,prepare_clocks=call('PO_NativeFieldReuse_Run'", "            if cached:hit_mem,hit_image=bytes(mem),bytes(bus.image)\n            before_field_image=bytes(bus.image)\n            ok,prepare_clocks=call('PO_NativeFieldReuse_Run'")
    a=source.index('            assert len(markers)==4 and before_consume is not None');b=source.index('            assert mem[COMMANDS+46]==args.capacity',a)
    source=source[:a]+'''            if cached:
                assert not markers and before_consume is None and not semantic_rows
                assert mem[REUSE+9]==1 and bytes(bus.image)==before_field_image and not bus_traffic['payload_writes']
                begin=stage_clocks=consume_clocks=foreground_clocks=0;entry_clocks=prepare_clocks
            else:
                assert len(markers)==6 and before_consume is not None and mem[REUSE+9]==3
                fill_at=markers['PO_NativeForegroundRows_Fill'];mapper_at=markers['PO_NativeFieldBatch_Begin']
                stage_at_clock=markers['PO_NativeDirectCommands_Begin'];consume_at=markers['PO_NativeDirectCommands_Finish']
                begin=stage_at_clock-mapper_at;stage_clocks=consume_at-stage_at_clock;consume_clocks=prepare_clocks-consume_at
                foreground_clocks=mapper_at-fill_at;entry_clocks=fill_at
                assert prepare_clocks==entry_clocks+foreground_clocks+begin+stage_clocks+consume_clocks
                staged_mem,staged_image=before_consume
                assert b''.join(semantic_rows)==expected
            command=65536+int.from_bytes(mem[PLAN+4:PLAN+6],'little');stage_at=command+224
''' +source[b:]
    change("struct.pack('<IBB',pose,77,1)","struct.pack('<IBB',pose,77,0)")
    change("            assert all(at in allowed_fg for at,value in foreground_stores)\n            assert len(foreground_stores)==(0 if warm else 683)", """            foreground_stores=[(at,value) for at,value in foreground_stores if not cfbase<=at<cfbase+1664]
            assert all(at in allowed_fg for at,value in foreground_stores)
            assert len(foreground_stores)==(0 if warm else 683)""")
    a=source.index('            program,symbols,flash=reference_target');b=source.index('            artifact=args.output/',a)
    block=source[a:b]
    block=block.replace("            assert bytes(bus.image)==candidate_image,(match,tired,warm,'command/cache difference')", "            assert bytes(bus.image[:cfbase])==candidate_image[:cfbase] and bytes(bus.image[cfbase+1664:])==candidate_image[cfbase+1664:],(match,tired,warm,'command/cache difference')")
    source=source[:a]+'''            slot=cfbase+buffer*832
            assert candidate_image[slot:slot+5]==b'CF01\\1'
            cfg=bytes((match,case['height'],case['low_fe'],case['high_fe'],case['top'],case['bottom'],tired))+struct.pack('<HBBBH',7,buffer,64 if wide else 48,wide,command-65536)
            for address in (pair_layout['pixels'][buffer],pair_layout['tags'][buffer],pair_layout['dirty'][buffer]):cfg+=address.to_bytes(3,'little')
            cfg+=bytes(mem[RECORDS+10:RECORDS+12])+bytes(mem[COMMANDS+10:COMMANDS+14])+bytes(mem[CACHE+12:CACHE+15])
            assert len(cfg)==32 and candidate_image[slot+5:slot+37]==cfg
            assert candidate_image[slot+37:slot+293]==before_oam and candidate_image[slot+293:slot+504]==candidate_image[7962:8173]
            assert int.from_bytes(candidate_image[slot+504:slot+506],'little')==(sum(cfg)+sum(before_oam)+sum(candidate_image[7962:8173]))&65535
            assert candidate_image[slot+506:slot+510]==candidate_field
            assert int.from_bytes(candidate_image[slot+510:slot+512],'little')==(sum(candidate_field)^0xa751)
            tags=pair_layout['tags'][buffer]
            assert candidate_image[slot+512:slot+800]==candidate_image[tags:tags+288]
            assert int.from_bytes(candidate_image[slot+800:slot+802],'little')==sum(candidate_image[tags:tags+288])&65535
            other=cfbase+(buffer^1)*832
            assert candidate_image[other:other+832]==before_field_image[other:other+832]
            if cached:
                assert candidate_field==retained[buffer][0] and front_bytes(buffer)==retained[buffer][1]
                assert candidate_image[slot:slot+832]==retained[buffer][2]
            else:
'''+''.join('    '+line+'\n' for line in block.splitlines())+'''            retained[buffer]=(candidate_field,bytes(candidate_image[pair_layout['pixels'][buffer]:pair_layout['pixels'][buffer]+3168]+candidate_image[pair_layout['tags'][buffer]:pair_layout['tags'][buffer]+288]+candidate_image[pair_layout['dirty'][buffer]:pair_layout['dirty'][buffer]+1]+candidate_image[command:command+1520]),candidate_image[slot:slot+832])
'''+source[b:]
    change('warm=warm,source_pool_warm=iteration>=2,','warm=warm,cached_field=cached,source_pool_warm=iteration>=2,')
    change('fields=len(field_cases),matching_rows=', 'whole_field_reuse_integrated=True,produced_rows=sum(not c[\'cached_field\'] for c in field_cases)*144,cached_rows=sum(c[\'cached_field\'] for c in field_cases)*144,fields=len(field_cases),matching_rows=')
    change('    if args.faults:', '    cf_faults=[];cf_recoveries=[]\n    if args.faults:')
    position=source.index('    for path in (Path(__file__),')
    extra=(ROOT/'tools/native_field_reuse_renderer_faults.py').read_text()
    source=source[:position]+''.join('    '+line+'\n' for line in extra.splitlines())+source[position:]
    change('whole_field_reuse_integrated=True,', 'whole_field_reuse_integrated=True,whole_field_reuse_faults=cf_faults,recovery_preparations=cf_recoveries,')
    change('    for path,digest in bindings.items():assert',"    bind(ROOT/'tools/test_native_field_reuse_renderer.py');bind(ROOT/'tools/native_field_reuse_renderer_faults.py')\n    for path,digest in bindings.items():assert")
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
