#!/usr/bin/env python3
"""Exercise logical IRQ state changes while building/publishing/copying events."""
from pathlib import Path
import test_native_fused_events_renderer_v124 as fused
import test_native_reused_renderer as original

ROOT = Path(__file__).resolve().parents[1]

CHECKS = r'''
        healthy=(bytes(mem),bytes(bus.image))
        for site in ('event-store','ready-landed','copy-store'):
            for event in ('epoch','close','owner'):
                restore(*cold);mem[FIELD:FIELD+4]=b'\xa5'*4
                other=65536+int.from_bytes(mem[CATALOG+8+(buffer^1)*2:CATALOG+10+(buffer^1)*2],'little')
                old_front=bytes(bus.image[other:other+1520])
                old_metadata=tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))
                fused_fault=(site,event);fused_seen=False;fused_phase=None;fused_pending=False
                ok,_=call('PO_NativeImmutableReusedFight_Run',args)
                assert fused_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4,(site,event,'fused event fault')
                fused_fault=None;fused_phase=None;fused_pending=False
                assert bytes(bus.image[other:other+1520])==old_front
                assert tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))==old_metadata
                assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                fault_counts['fused-'+site+'-'+event]+=1
                put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1)
                call('PO_TableReset',{})
                assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
                assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
                check_result('fused-recovery-'+site+'-'+event,expected,reference_field)
                assert details[-1]['mode']==1
                fault_counts['fused-fresh-cold-recovery']+=1
        restore(*healthy)
'''


def main():
    old = 'nonlocal stages,observed,profile,dispatch,fault,fault_seen'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + ',fused_fault,fused_seen,fused_phase,fused_pending')
    old = '        warm=(bytes(mem),bytes(bus.image))\n'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + CHECKS)

    def compile_faults(source, filename, mode, *args, **kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            old = '    def put(n,v,size=1):'
            assert source.count(old) == 1
            source = source.replace(old, '    fused_fault=None;fused_seen=False;fused_phase=None;fused_pending=False\n' + old)
            old = '            nonlocal last_instruction,sparse_seen\n'
            assert source.count(old) == 1
            source = source.replace(old, '''            nonlocal last_instruction,sparse_seen,fused_seen,fused_phase,fused_pending
            if fused_fault and not fused_seen:
                if pc==symbols['PO_NativeFieldBatch_Begin']:fused_phase='mapper'
                if pc==symbols['PO_NativeFieldEvents_Copy']:fused_phase='copy'
                site,event=fused_fault;op,operands=program[pc][:2];z=r[30]|r[31]<<8;x=r[26]|r[27]<<8
                selected=(site=='event-store' and fused_phase=='mapper' and op=='st' and operands==['Z','r18'] and WORK+120<z<WORK+138) or (site=='copy-store' and fused_phase=='copy' and op=='st' and operands==['X+','r18'] and WORK<=x<WORK+18)
                if site=='ready-landed' and fused_pending:
                    assert mm[WORK+428] in (232,240)
                    selected=True
                if site=='ready-landed' and fused_phase=='mapper' and op=='st' and operands==['Z','r18'] and z==WORK+428 and r[18] in (232,240):fused_pending=True
                if selected:
                    fused_seen=True;fused_phase=None
                    if event=='epoch':put('po_epoch',(get('po_epoch')+1)&255)
                    elif event=='close':put('po_native_prepare_open',0)
                    else:put('po_native_source_front',get('po_native_source_front')^1)
''')
            old = '    for number,(family,c,expected_rows) in enumerate(fixtures):'
            assert source.count(old) == 1
            source = source.replace(old, '''    fixtures=[(family,c,rows) for family,c,rows in fixtures if c['snapshot_file']=='m11-pressure.snapshots.z' and c['snapshot']==0]
    assert len(fixtures)==1
''' + old)
            old = "\n    bind(ROOT/'tools/test_native_fused_events_renderer_v124.py')"
            assert source.count(old) == 1
            source = source.replace(old, old + "\n    bind(ROOT/'tools/test_native_fused_event_faults_v124.py')")
        return compile(source, filename, mode, *args, **kwargs)

    fused.compile = compile_faults
    try:
        fused.main()
    finally:
        del fused.compile


if __name__ == '__main__':
    main()
