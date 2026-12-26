#!/usr/bin/env python3
"""Interrupt the streaming arena's ready store, full-key copy and row result."""
from pathlib import Path
import test_native_streaming_foreground_v126 as streaming
import test_native_reused_renderer as original

ROOT = Path(__file__).resolve().parents[1]

CHECKS = r'''
        healthy=(bytes(mem),bytes(bus.image))
        for site in ('group-ready','fullkey-copy','row-ready'):
            for event in ('epoch','close','owner'):
                restore(*cold);mem[FIELD:FIELD+4]=b'\xa5'*4
                other=65536+int.from_bytes(mem[CATALOG+8+(buffer^1)*2:CATALOG+10+(buffer^1)*2],'little')
                old_front=bytes(bus.image[other:other+1520])
                old_metadata=tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))
                stream_fault=(site,event);stream_seen=False;stream_copy=False;stream_pending=False
                ok,_=call('PO_NativeImmutableReusedFight_Run',args)
                assert stream_seen and not ok and mem[FIELD:FIELD+4]==b'\xa5'*4,(site,event,'streaming fault')
                stream_fault=None;stream_copy=False;stream_pending=False
                assert bytes(bus.image[other:other+1520])==old_front
                assert tuple(get(n,z) for n,z in (('po_command_front',2),('po_native_initial_trim',1),('po_native_erase_gap',1)))==old_metadata
                assert not call('PO_NativeImmutableCommands_Publish',{24:COMMANDS&255,25:COMMANDS>>8})[0]
                fault_counts['streaming-'+site+'-'+event]+=1
                put('po_epoch',92);put('po_native_prepare_open',1);put('po_native_source_front',buffer^1)
                call('PO_TableReset',{})
                assert call('PO_NativeForegroundImmutable_Init',{24:INDEX&255,25:INDEX>>8,22:m})[0]
                assert call('PO_NativeDirectMetadata_Init',{24:READER&255,25:READER>>8,22:(WORK+432)&255,23:(WORK+432)>>8})[0]
                check_result('streaming-recovery-'+site+'-'+event,expected,reference_field)
                assert details[-1]['mode']==1 and details[-1]['actual_streamed_foreground_rows']==144
                fault_counts['streaming-fresh-cold-recovery']+=1
        restore(*healthy)
'''


def main():
    old = 'nonlocal stages,observed,profile,dispatch,fault,fault_seen'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + ',stream_fault,stream_seen,stream_copy,stream_pending')
    old = '        warm=(bytes(mem),bytes(bus.image))\n'
    assert original.CHECKS.count(old) == 1
    original.CHECKS = original.CHECKS.replace(old, old + CHECKS)

    def compile_faults(source, filename, mode, *args, **kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            old = '    def put(n,v,size=1):'
            assert source.count(old) == 1
            source = source.replace(old, '    stream_fault=None;stream_seen=False;stream_copy=False;stream_pending=False\n' + old)
            old = '            nonlocal last_instruction,sparse_seen\n'
            assert source.count(old) == 1
            source = source.replace(old, '''            nonlocal last_instruction,sparse_seen,stream_seen,stream_copy,stream_pending
            if stream_fault and not stream_seen:
                site,event=stream_fault
                if pc==symbols['PO_NativeStreamingForeground_FullKey']:stream_copy=True
                selected=site=='row-ready' and pc==symbols['PO_NativeStreamingForeground_RowReady'] and r[24]==1
                op,operands=program[pc][:2]
                address=None
                if op in ('st','std'):
                    destination=operands[0];base=26 if destination.startswith('X') else 28 if destination.startswith('Y') else 30
                    address=(r[base]|r[base+1]<<8)+(int(destination[2:]) if len(destination)>2 and destination[1]=='+' else 0)
                if site=='group-ready' and stream_pending:
                    assert mm[FGROWS+339]==214
                    selected=True
                if site=='group-ready' and address==FGROWS+339 and r[int(operands[1][1:])]==214:stream_pending=True
                if site=='fullkey-copy' and stream_copy and address is not None and WORK+36<=address<WORK+341:selected=True
                if selected:
                    stream_seen=True;stream_copy=False;stream_pending=False
                    if event=='epoch':put('po_epoch',(get('po_epoch')+1)&255)
                    elif event=='close':put('po_native_prepare_open',0)
                    else:put('po_native_source_front',get('po_native_source_front')^1)
''')
            old = '    for number,(family,c,expected_rows) in enumerate(fixtures):'
            assert source.count(old) == 1
            source = source.replace(old, '''    fixtures=[(family,c,rows) for family,c,rows in fixtures if c['snapshot_file']=='m11-pressure.snapshots.z' and c['snapshot']==0]
    assert len(fixtures)==1
''' + old)
            old = "\n    bind(ROOT/'tools/test_native_streaming_foreground_v126.py')"
            assert source.count(old) == 1
            source = source.replace(old, old + "\n    bind(ROOT/'tools/test_native_streaming_faults_v126.py')")
        return compile(source, filename, mode, *args, **kwargs)

    streaming.compile = compile_faults
    try:
        streaming.main()
    finally:
        del streaming.compile


if __name__ == '__main__':
    main()
