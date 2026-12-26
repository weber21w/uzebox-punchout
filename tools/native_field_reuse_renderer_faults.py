# Inserted into the paired CF01 real renderer suite after ordinary pipeline faults.
if args.faults:
    hit_buffer=hit_mem[JOB+18];slot=cfbase+hit_buffer*832
    for label,lo,hi in (('hit-header',slot,slot+37),('hit-current-tags',pair_layout['tags'][hit_buffer],pair_layout['tags'][hit_buffer]+288),('hit-snapshot-tags',slot+512,slot+800)):
        for event in ('epoch','close','owner'):
            restore(hit_mem,hit_image);mem[FIELD:FIELD+4]=b'\xa5'*4
            fault=('read',lo,hi,event);fault_seen=False
            ok,c=call('PO_NativeFieldReuse_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
            assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4
            assert mem[REUSE+8]==3 and mem[REUSE+9]==0 and mem[COMMANDS+43]==0 and not bus.stores
            cf_faults.append(dict(phase=label,event=event));fault=None
    cold_buffer=cold_mem[JOB+18];slot=cfbase+cold_buffer*832
    for event in ('epoch','close','owner'):
        restore(cold_mem,cold_image);mem[FIELD:FIELD+4]=b'\xa5'*4
        owner=mem[symbols['po_native_source_front']&65535];protected=front_bytes(owner)
        fault=('write',slot+4,slot+5,event,'cf_commit');fault_seen=False
        ok,c=call('PO_NativeFieldReuse_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
        assert fault_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4 and bus.image[slot+4]==1
        assert mem[REUSE+8]==3 and mem[REUSE+9]==0 and mem[COMMANDS+43]==0 and front_bytes(owner)==protected
        cf_faults.append(dict(phase='physically-ready-commit',event=event));fault=None
        # Fresh admission must take Prepare/real production despite physical ready=1.
        put('po_epoch',79);put('po_native_prepare_open',1);put('po_native_source_front',owner)
        recovered,c=call('PO_NativeFieldReuse_Run',{24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8})
        assert recovered and mem[REUSE+9]==3 and 'PO_NativeFieldReuseReference_Prepare' in markers and 'PO_NativeFieldReuseReference_Commit' in markers
        assert b''.join(semantic_rows)==expected and mem[FIELD:FIELD+4]==retained[cold_buffer][0]
        assert front_bytes(owner)==protected
        assert call('PO_NativeDirectCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
        assert mem[symbols['po_native_source_front']&65535]==cold_buffer and not mem[symbols['po_native_prepare_open']&65535]
        cf_recoveries.append(dict(event=event,clocks=c,semantic_sha256=hashlib.sha256(expected).hexdigest()))
    print('PASS CF01 hit/physical-ready faults',len(cf_faults),'fresh recoveries',len(cf_recoveries),flush=True)
