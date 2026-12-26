#!/usr/bin/env python3
"""Observe every streamed FG result and keep original-C row/command/fault proof."""
from pathlib import Path
import test_native_fused_events_renderer_v124 as fused

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, (old, source.count(old))
        source = source.replace(old, new)

    source = source.replace('PO_NativeForegroundSRAM_Fill', 'PO_NativeStreamingForeground_Init')
    source = source.replace('observed=[];', 'observed=[];fg_observed=[];')
    source = source.replace('nonlocal stages,observed,profile,dispatch', 'nonlocal stages,observed,profile,dispatch,fg_observed')
    old = "                if pc==symbols['PO_NativeImmutableCommands_Push']:"
    change(old, '''                if pc==symbols['PO_NativeStreamingForeground_RowReady'] and r[24]:
                    at=r[16]|r[17]<<8
                    assert mm[at+2:at+4]==b'\\0\\0'
                    fg_observed.append((r[14],bytes(mm[at:at+2])+bytes((mm[at+8],))))
''' + old)
    change("                assert bytes(mem[FGROWS:FGROWS+432])==bytes(expected_fg),(family,m,'foreground SRAM')",
           "                assert fg_observed==[(80+i,bytes(expected_fg[i*3:i*3+3])) for i in range(144)],(family,m,'actual streamed foreground')")
    change("full_fg=bytes(mem[FGROWS:FGROWS+432]);full_semantic=list(observed)",
           'full_fg=list(fg_observed);full_semantic=list(observed)')
    change('assert bytes(mem[FGROWS:FGROWS+432])==full_fg and observed==full_semantic',
           'assert fg_observed==full_fg and observed==full_semantic')
    change('assert all(mem[FGROWS+i*3:FGROWS+i*3+3]==full_fg[i*3:i*3+3] for i in dirty)',
           "assert fg_observed==[full_fg[i] for i in dirty],('partial actual FG results',at)")
    old = "            if mode==2:assert not writes and not stages and not observed,(label,'hit must not produce/write')"
    change(old, '''            actual_fg=(C.c_ubyte*432)()
            assert host.foreground_frame(array(bytes(mem[OAM:OAM+256])),*mem[SOURCE+3:SOURCE+8],actual_fg)
            selected=[] if mode==2 else list(range(144)) if mode==1 or dirty>127 else [i for i in range(144) if mask[i>>3]&(1<<(i&7))]
            assert fg_observed==[(80+i,bytes(actual_fg[i*3:i*3+3])) for i in selected],(label,'original C streamed FG oracle')
            if mode==2:assert not writes and not stages and not observed and not fg_observed,(label,'hit must not produce/write')''')
    old = "            result=dict(label=label,mode=mode,dirty_rows=dirty,prepare_clocks=cost,"
    change(old, "            result=dict(actual_streamed_foreground_rows=len(fg_observed)," + old.split('result=dict(', 1)[1])
    change('live_foreground_SRAM_production_executed=True,',
           'streamed_foreground_results_observed=True,private_foreground_arena_ABI=214,original_full_foreground_table_produced=False,')
    old = "\n    bind(ROOT/'tools/test_native_fused_events_renderer_v124.py')"
    change(old, old + "\n    bind(ROOT/'tools/test_native_streaming_foreground_v126.py')")
    return source


def main():
    def compile_stream(source, filename, mode, *args, **kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            source = variant(source)
        return compile(source, filename, mode, *args, **kwargs)
    fused.compile = compile_stream
    try:
        fused.main()
    finally:
        del fused.compile


if __name__ == '__main__':
    main()
