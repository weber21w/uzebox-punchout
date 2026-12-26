#!/usr/bin/env python3
"""Interrupt actual prepared-key entry, compact store and return; recover cold."""
from pathlib import Path
import test_native_fused_events_renderer_v124 as fused
import test_native_reused_renderer as original

ROOT = Path(__file__).resolve().parents[1]

CHECKS = r'''
        healthy=(bytes(mem),bytes(bus.image))
        for site in ('entry','compact-store','return'):
            for event in ('epoch','close','owner'):
                restore(*cold);mem[FIELD:FIELD+4]=b'\xa5'*4
                other=65536+int.from_bytes(mem[CATALOG+8+(buffer^1)*2:CATALOG+10+(buffer^1)*2],'little')
                old_front=bytes(bus.image[other:other+1520])
                old_metadata=tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))
                key_fault=(site,event);key_seen=False;key_phase=False
                ok,_=call('PO_NativeImmutableReusedFight_Run',args)
                assert key_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4,(site,event,'prepared key fault')
                key_fault=None;key_phase=False
                assert bytes(bus.image[other:other+1520])==old_front
                assert tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))==old_metadata
                assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                fault_counts['prepared-key-'+site+'-'+event]+=1
                put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1)
                call('PO_TableReset',{})
                assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
                assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
                check_result('prepared-key-recovery-'+site+'-'+event,expected,reference_field)
                assert details[-1]['mode']==1
                fault_counts['prepared-key-fresh-cold-recovery']+=1
        restore(*healthy)
'''


def main():
    old = 'nonlocal stages,observed,profile,dispatch,fault,fault_seen'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + ',key_fault,key_seen,key_phase')
    old = '        warm=(bytes(mem),bytes(bus.image))\n'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + CHECKS)

    def compile_faults(source, filename, mode, *args, **kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            old = '    def put(n,v,size=1):'
            assert source.count(old) == 1
            source = source.replace(old, '''    key_fault=None;key_seen=False;key_phase=False
    key_return=next(pc for pc,(op,*_) in sorted(program.items()) if pc>=symbols['PO_NativeForegroundPrepared_Key'] and op=='ret')
''' + old)
            old = '            nonlocal last_instruction,sparse_seen\n'
            assert source.count(old) == 1
            source = source.replace(old, '''            nonlocal last_instruction,sparse_seen,key_seen,key_phase
            if key_fault and not key_seen:
                site,event=key_fault
                entry=pc==symbols['PO_NativeForegroundPrepared_Key']
                if entry:key_phase=True
                op,operands=program[pc][:2];y=r[28]|r[29]<<8
                selected=(site=='entry' and entry) or (site=='compact-store' and key_phase and op=='st' and operands==['Y+','r18'] and WORK+23<=y<WORK+267) or (site=='return' and key_phase and pc==key_return)
                if selected:
                    key_seen=True;key_phase=False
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
            source = source.replace(old, old + "\n    bind(ROOT/'tools/test_native_prepared_key_faults_v125.py')")
        return compile(source, filename, mode, *args, **kwargs)

    fused.compile = compile_faults
    try:
        fused.main()
    finally:
        del fused.compile


if __name__ == '__main__':
    main()
