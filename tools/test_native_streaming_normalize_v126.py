#!/usr/bin/env python3
"""Retain2023 independent compact-key cases with a disjoint full-key arena."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

WRAPPER = r'''
.section .text.PO_NativeForegroundPrepared_Key,"ax",@progbits
.global PO_NativeForegroundPrepared_Key
.type PO_NativeForegroundPrepared_Key,@function
PO_NativeForegroundPrepared_Key:
 push r14
 push r15
 movw r14,r22
 movw r18,r22
 ldi r22,0
 ldi r23,14
 ldi r20,lo8(307)
 ldi r21,hi8(307)
 call PO_NativeFieldForeground
 cpi r24,255
 brne 1f
 cpi r25,255
 breq 2f
1:
 movw r22,r24
 ldi r24,0
 ldi r25,14
 movw r20,r14
 subi r20,lo8(-18)
 sbci r21,hi8(-18)
 call PO_NativeStreamingForeground_Normalize
2:
 pop r15
 pop r14
 ret
.size PO_NativeForegroundPrepared_Key,.-PO_NativeForegroundPrepared_Key
'''


if __name__ == '__main__':
    base = ROOT / 'tools/test_native_prepared_key_v125.py'
    source = base.read_text()
    old = "    sources = [asm, fg, ROOT / 'src/NativeForegroundPreparedKey.s', ROOT / 'src/NativeForegroundKeyFast.s']"
    assert source.count(old) == 1
    source = source.replace(old, '''    from generate_native_streaming_foreground_v126 import normalize as normalize_assembly
    normalization=write('normalize.s',normalize_assembly(bind(ROOT/'src/NativeForegroundPreparedKey.s').decode()))
    wrapper=write('prepared-test-wrapper.s',TEST_WRAPPER)
    sources=[asm,fg,normalization,wrapper,ROOT/'src/NativeForegroundKeyFast.s']''')
    old = 'allowed |= set(range(WORK + 18, WORK + 328))'
    assert source.count(old) == 1
    source = source.replace(old, old + ' | set(range(0xe00,0xe00+307))')
    old = '    for path, expected in bindings.items():'
    assert source.count(old) == 1
    source = source.replace(old, "    bind(ROOT/'tools/test_native_streaming_normalize_v126.py')\n    bind(ROOT/'tools/generate_native_streaming_foreground_v126.py')\n" + old)
    old = 'actual_AVR=True, cases=len(cases),'
    assert source.count(old) == 1
    source = source.replace(old, 'actual_AVR=True, disjoint_full_and_compact_key_arenas=True, full_key_bytes_preserved=True, cases=len(cases),')
    # In addition to the original output checks, assert normalization did not
    # modify even one full-key byte. The wrapper's actual selector result is
    # independently reconstructed from original OAM, including priority.
    old = "        assert new == want, (index, kind, 'length', new, want)"
    assert source.count(old) == 1
    source = source.replace(old, old + '''
        if want!=65535:
            full=bytes((match,scroll))+foreground_key(oam,height,low,high,y)
            assert mem[0xe00:0xe00+len(full)]==full,(index,kind,'full ordered priority key preserved')''')
    exec(compile(source, str(base), 'exec'), dict(__name__='__main__', __file__=str(base), TEST_WRAPPER=WRAPPER))
