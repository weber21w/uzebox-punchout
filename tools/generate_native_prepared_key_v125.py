"""Use the checked mapper-filtered selector for normalized foreground keys."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    result = []
    for source in sources:
        replacement = None
        if source.name == 'NativeForegroundRowsPrepared.c':
            text = bind(source).decode()
            old = '#define KEY_AT 18'
            assert text.count(old) == 1
            text = text.replace(old, 'extern u16 PO_NativeForegroundPrepared_Key(const PO_NativeRowSource*,u8*);\n' + old)
            old = 'PO_NativeForeground_Key(&row,work+KEY_AT,PO_NATIVE_FOREGROUND_MAX_BYTES)'
            assert text.count(old) == 1
            text = text.replace(old, 'PO_NativeForegroundPrepared_Key(&row,work)')
            replacement = out / 'NativeForegroundRowsFiltered.c'
        elif source.name == 'NativeForegroundPatchPrepared.s':
            text = bind(source).decode()
            old = ''' movw r22,r6
 subi r22,lo8(-18)
 sbci r23,hi8(-18)
 ldi r20,249
 clr r21
 call PO_NativeForeground_Key'''
            assert text.count(old) == 1
            text = text.replace(old, ''' movw r22,r6
 call PO_NativeForegroundPrepared_Key''')
            replacement = out / 'NativeForegroundPatchFiltered.s'
        if replacement:
            replacement.write_text(text)
            bind(replacement)
        result.append(replacement or source)
    bind(Path(__file__))
    bind(ROOT / 'src/NativeForegroundPreparedKey.s')
    return result + [ROOT / 'src/NativeForegroundPreparedKey.s']
