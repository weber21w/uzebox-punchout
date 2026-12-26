#!/usr/bin/env python3
"""Compare IF01 cold/hit/dirty preparations with the executed full renderer."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CHECKS=r'''
    def exercise_reuse(ready,expected,command,cfg,c):
        nonlocal stages,observed,profile,dispatch,fault,fault_seen
        saved=(bytes(mem),bytes(bus.image));restore(*ready)
        init={24:REUSE&255,25:REUSE>>8,22:CATALOG&255,23:CATALOG>>8,20:7,21:0}
        args={24:JOB&255,25:JOB>>8,22:REUSE&255,23:REUSE>>8,20:FIELD&255,21:FIELD>>8}
        full_args={24:JOB&255,25:JOB>>8,22:FIELD&255,23:FIELD>>8}
        assert call('PO_NativeImmutableReuse_Init',init)[0]
        base=int.from_bytes(mem[REUSE+2:REUSE+6],'little');slot=base+832*buffer
        cold=(bytes(mem),bytes(bus.image));details=[]
        def check_result(label,reference,reference_field):
            nonlocal stages,observed,profile,dispatch
            previous=bytes(bus.image);w0=len(bus.stores);r0=len(bus.reads)
            mem[FIELD:FIELD+4]=b'\xa5'*4
            stages={};observed=[];profile=Counter();dispatch=Counter()
            ok,cost=call('PO_NativeImmutableReusedFight_Run',args,collect=True)
            assert ok,(label,'reuse failed',mem[REUSE:REUSE+34].hex(),mem[STREAM:STREAM+31].hex(),mem[READER:READER+28].hex())
            assert bytes(mem[FIELD:FIELD+4])==reference_field,(label,'field')
            assert bytes(bus.image[command:command+1520])==reference,(label,'command',next((i for i,(x,y) in enumerate(zip(bus.image[command:command+1520],reference)) if x!=y),None))
            writes=bus.stores[w0:];ncommand=sum(command<=at<command+1520 for at,value in writes)
            assert all(command<=at<command+1520 or slot<=at<slot+832 for at,value in writes),(label,'SPI write bounds')
            for lo,hi in ((0,min(slot,command)),(min(slot+832,command+1520),max(slot,command)),(max(slot+832,command+1520),len(previous))):
                if hi>lo:assert bytes(bus.image[lo:hi])==previous[lo:hi],(label,'immutable bytes')
            mode=mem[REUSE+15];mask=bytes(mem[REUSE+16:REUSE+34]);dirty=sum(b.bit_count() for b in mask)
            if mode==2:assert not writes and not stages and not observed,(label,'hit must not produce/write')
            elif mode==1 or dirty>64:assert ncommand==1520 and len(observed)==144,(label,'full fallback')
            else:assert ncommand==dirty*9 and len(observed)==dirty,(label,'partial rows',ncommand,dirty,len(observed))
            # The opcode for dirty row0 belongs in seed record151; all other
            # row opcodes belong in the preceding temporal command record.
            if mode==3 and dirty<=64:
                addresses=[]
                for i in range(144):
                    if mask[i>>3]&(1<<(i&7)):addresses+=list(range(command+(i-1 if i else 151)*10,command+(i-1 if i else 151)*10+3))+list(range(command+i*10+3,command+i*10+9))
                assert [at for at,value in writes if command<=at<command+1520]==addresses,(label,'temporal patch addresses')
            result=dict(label=label,mode=mode,dirty_rows=dirty,prepare_clocks=cost,payload_reads=len(bus.reads)-r0,payload_writes=len(writes),command_writes=ncommand,command_sha256=hashlib.sha256(reference).hexdigest(),instruction_profile=dict(profile))
            assert sum(profile.values())==cost
            details.append(result)
            print('PASS IF01',m,label,'mode',mode,'dirty',dirty,'clocks',cost,'writes',len(writes),flush=True)
            return result
        reference_field=struct.pack('<HBB',command-65536,21,112 if wide else 0)
        check_result('cold',expected,reference_field)
        warm=(bytes(mem),bytes(bus.image))
        check_result('identical-input',expected,reference_field)
        assert details[-1]['mode']==2
        assert call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
        assert get('po_native_source_front')==buffer and get('po_command_front',2)==command-65536
        # These are immutable snapshots captured from executed ROM behavior,
        # not fabricated foreground tables. Do not claim new ROM execution.
        from capture_native_display import metadata
        snapshots=unpack(ROOT/'build/native-roster-display-v54'/c['snapshot_file'])
        restore(*warm)
        steps=(1,2,3,4,46,47,48,56,57,68,69) if m==11 and c['snapshot_file']=='m11-pressure.snapshots.z' and c['snapshot']==0 else (1,2,3,4)
        for step in steps:
            at=c['snapshot']+step
            if at>=len(snapshots):break
            snapshot=snapshots[at];meta=metadata(snapshot)
            mem[OAM:OAM+256]=snapshot[2048:2304]
            mem[SOURCE:SOURCE+8]=struct.pack('<H6B',OAM,80,meta['height_shadow'],meta['low_fe'],meta['high_fe'],m,meta['bottom_scroll'])
            mem[JOB+16]=meta['top_scroll']
            bus.image[7962:8173]=bytes(snapshot[p-8192] for p in positions)
            candidate=(bytes(mem),bytes(bus.image))
            call('PO_TableReset',{});stages={};observed=[];profile=Counter();dispatch=Counter()
            assert call('PO_NativeImmutableFight_Run',full_args,collect=True)[0],('native snapshot full renderer',m,at)
            reference=bytes(bus.image[command:command+1520]);field=bytes(mem[FIELD:FIELD+4]);full_fg=bytes(mem[FGROWS:FGROWS+432]);full_semantic=list(observed)
            restore(*candidate);check_result('native-snapshot-'+str(at),reference,field)
            mode=mem[REUSE+15];mask=bytes(mem[REUSE+16:REUSE+34]);dirty=[i for i in range(144) if mask[i>>3]&(1<<(i&7))]
            if mode!=2:
                if len(dirty)>64 or mode==1:assert bytes(mem[FGROWS:FGROWS+432])==full_fg and observed==full_semantic
                else:
                    assert observed==[full_semantic[i] for i in dirty],('partial semantic rows',at)
                    assert all(mem[FGROWS+i*3:FGROWS+i*3+3]==full_fg[i*3:i*3+3] for i in dirty)
        if a.faults:
            for event in ('epoch','close','owner'):
                for kind,position,state in (('read',37,warm),('write',1,cold),('write',1521,cold),('write',2059,cold)):
                    restore(*state);mem[FIELD:FIELD+4]=b'\xa5'*4;fault=(kind,position,event);fault_seen=False
                    ok,_=call('PO_NativeImmutableReusedFight_Run',args);assert fault_seen and not ok,(kind,position,event,'reuse fault')
                    fault=None;assert mem[FIELD:FIELD+4]==b'\xa5'*4
                    assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                    fault_counts['reuse-'+kind+'-'+event]+=1
            # The final ready byte may physically land before an interrupt.
            # The failed state must force a cold rebuild on the next window.
            restore(*cold);fault=('write',2059,'epoch');fault_seen=False
            assert not call('PO_NativeImmutableReusedFight_Run',args)[0] and fault_seen;fault=None
            put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1)
            assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
            assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
            check_result('late-ready-fault-recovery',expected,reference_field);assert details[-1]['mode']==1
            fault_counts['reuse-late-ready-recovery']+=1
        restore(*saved)
        return details
'''
def main():
    base=ROOT/'tools/test_native_immutable_renderer.py';source=base.read_text()
    def change(old,new):
        nonlocal source
        assert source.count(old)==1,(old,source.count(old));source=source.replace(old,new)
    change('SPANS=((FGROWS,432)', 'REUSE=0x600\nSPANS=((REUSE,34),(FGROWS,432)')
    source=source.replace('(STREAM,26)','(STREAM,31)').replace('STREAM+26','STREAM+31')
    change("if name=='PO_NativeImmutableFight_Run':", "if name in ('PO_NativeImmutableFight_Run','PO_NativeImmutableReusedFight_Run'):")
    change("if pc==symbols[function]:assert function not in stages;stages[function]=t", "if pc==symbols[function]:\n                        assert name=='PO_NativeImmutableReusedFight_Run' or function not in stages\n                        stages.setdefault(function,t)")
    change("                    at=r[22]|r[23]<<8;observed.append(bytes(mm[at:at+11]))", "                    at=r[22]|r[23]<<8;observed.append(bytes(mm[at:at+11]))\n                if pc==symbols['PO_NativeImmutableReusedFight_Visit'] and r[20]==1:\n                    at=r[18]|r[19]<<8;observed.append(bytes(mm[at:at+11]))")
    change('    for number,(family,c,expected_rows) in enumerate(fixtures):',CHECKS+'\n    for number,(family,c,expected_rows) in enumerate(fixtures):')
    change("                print('PASS live immutable'", "                case['reuse']=exercise_reuse(ready,expected,command,cfg,c)\n                print('PASS live immutable'")
    change('    for path in (Path(__file__),',"    bind(ROOT/'tools/test_native_reused_renderer.py')\n    for path in (Path(__file__),")
    change('live_foreground_SRAM_production_executed=True,','live_foreground_SRAM_production_executed=True,immutable_exact_input_and_dirty_reuse_executed=True,')
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
if __name__=='__main__':main()
