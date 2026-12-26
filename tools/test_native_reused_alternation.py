#!/usr/bin/env python3
"""Check shared IF01 state across actual alternating publication operations."""
import test_native_reused_renderer as base
ALTERNATE=r'''
        bind(ROOT/'tools/test_native_reused_alternation.py')
        restore(*warm)
        original_command,original_slot=command,slot
        assert call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
        for step in range(4):
            next_buffer=buffer^((step+1)&1)
            assert get('po_native_source_front')==next_buffer^1
            put('po_native_prepare_open',1);mem[JOB+18]=next_buffer
            command=65536+int.from_bytes(mem[CATALOG+8+next_buffer*2:CATALOG+10+next_buffer*2],'little')
            slot=base+next_buffer*832
            other=65536+int.from_bytes(mem[CATALOG+8+(next_buffer^1)*2:CATALOG+10+(next_buffer^1)*2],'little')
            old_front=bytes(bus.image[other:other+1520])
            result=check_result('alternating-publication-'+str(step),expected,struct.pack('<HBB',command-65536,21,112 if wide else 0))
            assert result['mode']==(1 if step==0 else 2)
            assert bytes(bus.image[other:other+1520])==old_front
            assert call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
            assert get('po_native_source_front')==next_buffer and not get('po_native_prepare_open')
        command,slot=original_command,original_slot
        for address in (OAM+222,WORK+414,BATCH+216,FGROWS+398,REUSE):
            restore(*warm);altered=dict(args)
            if address==REUSE:altered[20]=REUSE&255;altered[21]=REUSE>>8
            else:
                mem[address:address+34]=mem[REUSE:REUSE+34]
                altered[22]=address&255;altered[23]=address>>8
            before=bytes(mem[FIELD:FIELD+4]);assert not call('PO_NativeImmutableReusedFight_Run',altered)[0]
            assert not bus.reads and not bus.stores and bytes(mem[FIELD:FIELD+4])==before
            fault_counts['reuse-cache-alias-rejection']+=1
'''
if __name__=='__main__':
    needle='        if a.faults:';assert base.CHECKS.count(needle)==1
    base.CHECKS=base.CHECKS.replace(needle,ALTERNATE+'\n'+needle)
    base.main()
