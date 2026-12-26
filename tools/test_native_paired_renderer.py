#!/usr/bin/env python3
"""Full row renderer, independent C pair commands, ownership and publication."""
from pathlib import Path
from test_native_event_stream_avr import variant as previous
ROOT=Path(__file__).resolve().parents[1]

def variant(source):
    source=previous(source)
    def change(old,new):
        nonlocal source
        assert source.count(old)==1,(old,source.count(old));source=source.replace(old,new)
    change('RECORDS,CACHE,ROW=0x640,0x680,0x6c0,0x6e0,0x700','RECORDS,CACHE,ROW=0x640,0x680,0x6c0,0x6e0,0x710')
    change('(CACHE,20)','(CACHE,42)')
    change("assert 'PO_NativeDirectCommands_Publish' not in symbols", "assert 'PO_NativeDirectCommands_Publish' in symbols")
    change("reference_folder=ROOT/f'build/native-fight-plan-{cc}-v88'", "reference_folder=ROOT/f'build/native-pair-command-reference-{cc}-v106'")
    source=source.replace("reference_folder/'rows.elf'", "reference_folder/'commands.elf'").replace("reference_folder/'rows.bin'", "reference_folder/'commands.bin'")
    source=source.replace('PO_NativeDirectCommands_PushReference','PO_NativeDirectCommands_Push')
    change("            call('PO_TableReset',{})\n",'')
    change("            put('po_epoch',77);put('po_native_prepare_open',1);put('po_opponent',match)","            put('po_epoch',77);put('po_native_prepare_open',1);put('po_native_source_front',live_owner)")
    change("        put('po_epoch',77);put('po_native_prepare_open',1);put('po_opponent',match)","        put('po_epoch',77);put('po_native_prepare_open',1);put('po_opponent',match);put('po_native_source_front',(number&1)^1)")
    change('        for warm in (False,True):\n            buffer=(number+warm)&1;wide=(number+warm)&1', '''        pair_layout=layout['native_source_pair']
        def front_bytes(owner):
            at=pair_layout['pixels'][owner];ta=pair_layout['tags'][owner];dirty=pair_layout['dirty'][owner]
            command=layout['fixed_addresses']['command_back' if owner else 'command_front']
            return bytes(bus.image[at:at+3168]+bus.image[ta:ta+288]+bus.image[dirty:dirty+1]+bus.image[command:command+1520])
        for iteration in range(4):
            warm=bool(iteration);buffer=(number+iteration)&1;wide=buffer
            put('po_native_prepare_open',1);live_owner=mem[symbols['po_native_source_front']&65535]
            assert buffer==(live_owner^1)
            front_before=front_bytes(live_owner)
            front_meta=tuple(mem[symbols[n]&65535:(symbols[n]&65535)+size] for n,size in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))''')
    change("            ok,prepare_clocks=call('PO_NativeFightEvents_Run'", '''            original_job_buffer=mem[JOB+18];mem[JOB+18]=live_owner;store_count=len(bus.stores)
            assert not call('PO_NativeFightEvents_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})[0]
            assert len(bus.stores)==store_count and mem[FIELD:FIELD+4]==b'\\xa5'*4 and front_bytes(live_owner)==front_before
            mem[JOB+18]=original_job_buffer
            ok,prepare_clocks=call('PO_NativeFightEvents_Run\'''')
    change('            assert len(markers)==4 and before_consume is not None', '''            assert front_bytes(live_owner)==front_before
            assert tuple(mem[symbols[n]&65535:(symbols[n]&65535)+size] for n,size in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))==front_meta
            assert len(markers)==4 and before_consume is not None''')
    change("artifact=args.output/f'c{number:02}-w{int(warm)}.commands'", "artifact=args.output/f'c{number:02}-i{iteration}.commands'")
    change('warm=warm,buffer=buffer,wide=wide,capacity=args.capacity,begin_clocks=', 'warm=warm,source_pool_warm=iteration>=2,old_front_unchanged=True,publication_verified=True,buffer=buffer,wide=wide,capacity=args.capacity,begin_clocks=')
    change('            restore(candidate_mem,candidate_image)\n', '''            restore(candidate_mem,candidate_image)
            assert front_bytes(live_owner)==front_before
            mem[0x5f]=128
            assert call('PO_NativeDirectCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
            assert mem[0x5f]&128 and not mem[symbols['po_native_prepare_open']&65535]
            assert mem[symbols['po_native_source_front']&65535]==buffer and mem[COMMANDS+43]==3
            assert int.from_bytes(mem[symbols['po_command_front']&65535:(symbols['po_command_front']&65535)+2],'little')==command-65536
            assert mem[symbols['po_native_initial_trim']&65535]==candidate_field[2] and mem[symbols['po_native_erase_gap']&65535]==candidate_field[3]
''')
    change("                else:put('po_native_prepare_open',0)", "                elif fault[3]=='owner':put('po_native_source_front',mem[symbols['po_native_source_front']&65535]^1)\n                else:put('po_native_prepare_open',0)")
    change("            for event in ('epoch','close'):","            for event in ('epoch','close','owner'):")
    change('    for path,digest in bindings.items():assert', "    bind(ROOT/'tools/test_native_paired_renderer.py')\n    for path,digest in bindings.items():assert")
    change('fields=len(field_cases),matching_rows=', 'paired_source_ownership=True,wrong_front_buffer_rejected_before_SPI=True,old_front_sources_commands_unchanged=True,actual_combined_publication_executed=True,independent_C_Push_emit_probe_fill=True,fields=len(field_cases),matching_rows=')
    return source
if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_plan_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
