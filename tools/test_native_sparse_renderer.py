#!/usr/bin/env python3
"""Execute sparse skips in the actual graphics producer and interrupt each skip site."""
from pathlib import Path
import test_native_delta_renderer as delta
import test_native_reused_renderer as original
ROOT=Path(__file__).resolve().parents[1]

CHECKS=r'''
            if a.faults and m==11 and c['snapshot_file']=='m11-pressure.snapshots.z' and at==47:
                bind(ROOT/'tools/test_native_sparse_renderer.py')
                healthy=(bytes(mem),bytes(bus.image))
                for site in ('PO_NativeSparseLoop_Empty','PO_NativeSparseLoop_Advance','PO_NativeSparseLoop_Tail'):
                    for event in ('epoch','close','owner'):
                        restore(*candidate);mem[FIELD:FIELD+4]=b'\xa5'*4
                        other=65536+int.from_bytes(mem[CATALOG+8+(buffer^1)*2:CATALOG+10+(buffer^1)*2],'little')
                        previous_front=bytes(bus.image[other:other+1520])
                        front_metadata=tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))
                        sparse_fault=(site,event);sparse_seen=False
                        ok,_=call('PO_NativeImmutableReusedFight_Run',args)
                        assert sparse_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4,(site,event,'skip fault')
                        sparse_fault=None
                        assert bytes(bus.image[other:other+1520])==previous_front
                        assert tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))==front_metadata
                        assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                        fault_counts['sparse-skip-'+event]+=1
                        put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1)
                        call('PO_TableReset',{})
                        assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
                        assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
                        check_result('sparse-fault-recovery-'+site+'-'+event,reference,field)
                        assert details[-1]['mode']==1
                        fault_counts['sparse-skip-recovery']+=1
                restore(*healthy)
'''

def main():
    old='nonlocal stages,observed,profile,dispatch,fault,fault_seen';assert original.CHECKS.count(old)==1
    original.CHECKS=original.CHECKS.replace(old,old+',sparse_fault,sparse_seen')
    old='        if a.faults:';assert original.CHECKS.count(old)==1
    original.CHECKS=original.CHECKS.replace(old,CHECKS+'\n'+old)
    def compile_sparse(source,filename,mode,*args,**kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            old='    def put(n,v,size=1):';assert source.count(old)==1
            source=source.replace(old,'    sparse_fault=None;sparse_seen=False\n'+old)
            old='            nonlocal last_instruction\n';assert source.count(old)==1
            new='''            nonlocal last_instruction,sparse_seen
            if sparse_fault and not sparse_seen and pc==symbols[sparse_fault[0]]:
                sparse_seen=True
                if sparse_fault[1]=='epoch':put('po_epoch',(get('po_epoch')+1)&255)
                elif sparse_fault[1]=='close':put('po_native_prepare_open',0)
                else:put('po_native_source_front',get('po_native_source_front')^1)
'''
            source=source.replace(old,new)
            old='    for path in (Path(__file__),';assert source.count(old)==1
            source=source.replace(old,"    bind(ROOT/'tools/test_native_sparse_renderer.py')\n"+old)
        return compile(source,filename,mode,*args,**kwargs)
    delta.compile=compile_sparse
    try:delta.main()
    finally:del delta.compile

if __name__=='__main__':main()
