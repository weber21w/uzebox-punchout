#!/usr/bin/env python3
"""Interrupt the actual grouped parser at entry, first commit store and return.

Uses the full real-SPI producer on the captured match13 referee fixture and
executes fresh-epoch cold recovery. No row or foreground oracle is injected.
"""
from pathlib import Path
import test_native_sparse_renderer as sparse
import test_native_reused_renderer as original

ROOT = Path(__file__).resolve().parents[1]

CHECKS = r'''
        healthy=(bytes(mem),bytes(bus.image))
        for site in ('entry','first-store','return'):
            for event in ('epoch','close','owner'):
                restore(*cold);mem[FIELD:FIELD+4]=b'\xa5'*4
                other=65536+int.from_bytes(mem[CATALOG+8+(buffer^1)*2:CATALOG+10+(buffer^1)*2],'little')
                old_front=bytes(bus.image[other:other+1520])
                old_metadata=tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))
                payload_fault=(site,event);payload_seen=False;payload_inside=False
                ok,_=call('PO_NativeImmutableReusedFight_Run',args)
                assert payload_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4,(site,event,'parser fault')
                payload_fault=None;payload_inside=False
                assert bytes(bus.image[other:other+1520])==old_front
                assert tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))==old_metadata
                assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                fault_counts['payload-'+site+'-'+event]+=1
                put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1)
                call('PO_TableReset',{})
                assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
                assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
                check_result('payload-recovery-'+site+'-'+event,expected,reference_field)
                assert details[-1]['mode']==1
                fault_counts['payload-fresh-cold-recovery']+=1
        restore(*healthy)
'''


def main():
    old = 'nonlocal stages,observed,profile,dispatch,fault,fault_seen'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + ',payload_fault,payload_seen,payload_inside')
    old = '        warm=(bytes(mem),bytes(bus.image))\n'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + CHECKS)

    def compile_payload(source, filename, mode, *args, **kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            old = '    def put(n,v,size=1):'
            assert source.count(old) == 1
            source = source.replace(old, '''    payload_fault=None;payload_seen=False;payload_inside=False
    payload_return=next(at+size-2 for at,size,name in ranges if name=='PO_NativeIndependent_GroupExpand')
''' + old)
            old = '            nonlocal last_instruction,sparse_seen\n'
            assert source.count(old) == 1
            source = source.replace(old, '''            nonlocal last_instruction,sparse_seen,payload_seen,payload_inside
            if payload_fault and not payload_seen:
                if pc==symbols['PO_NativeIndependent_GroupExpand']:payload_inside=True
                site,event=payload_fault
                selected=(site=='entry' and pc==symbols['PO_NativeIndependent_GroupExpand']) or (payload_inside and site=='first-store' and program[pc][0:2]==('st',['Z+','r1'])) or (payload_inside and site=='return' and pc==payload_return)
                if selected:
                    payload_seen=True;payload_inside=False
                    if event=='epoch':put('po_epoch',(get('po_epoch')+1)&255)
                    elif event=='close':put('po_native_prepare_open',0)
                    else:put('po_native_source_front',get('po_native_source_front')^1)
''')
            old = '    for number,(family,c,expected_rows) in enumerate(fixtures):'
            assert source.count(old) == 1
            source = source.replace(old, '''    fixtures=[(family,c,rows) for family,c,rows in fixtures if c['snapshot_file']=='m13-defense.snapshots.z' and c['snapshot']==146]
    assert len(fixtures)==1
''' + old)
            old = "\n    bind(ROOT/'tools/test_native_sparse_renderer.py')"
            assert source.count(old) == 1
            source = source.replace(old, old + "\n    bind(ROOT/'tools/test_native_group_payload_live_v123.py')")
        return compile(source, filename, mode, *args, **kwargs)

    sparse.compile = compile_payload
    try:
        sparse.main()
    finally:
        del sparse.compile


if __name__ == '__main__':
    main()
