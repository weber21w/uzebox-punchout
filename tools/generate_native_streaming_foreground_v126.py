"""Share full ordered foreground selection in an explicit per-Run arena."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def normalize(source):
    start = source.index('.Lfpk_nonempty:\n')
    body = source[start:]
    old = ' movw r30,r14\n adiw r30,21'
    assert body.count(old) == 1
    body = body.replace(old, ' movw r30,r14')
    old = ' movw r30,r14\n adiw r30,18'
    assert body.count(old) == 1
    body = body.replace(old, ' movw r30,r28')
    old = ' movw r26,r30\n movw r28,r30'
    assert body.count(old) == 1
    body = body.replace(old, ' movw r26,r14\n adiw r26,2\n movw r28,r30')
    body = body[:body.index('.size PO_NativeForegroundPrepared_Key')]
    prefix = '''/* Checked field selector key24/length22/compact destination20 -> length24.
 * Private producer supplies an exact2+5N key, N0..61 and disjoint arenas.
 * No OAM/SPI read, input writes, static/caller allocation or header shortcut.
 */
.section .native_fg_fill,"ax",@progbits
.global PO_NativeStreamingForeground_Normalize
.hidden PO_NativeStreamingForeground_Normalize
.type PO_NativeStreamingForeground_Normalize,@function
PO_NativeStreamingForeground_Normalize:
 .irp reg,12,13,14,15,16,17,28,29
 push r\\reg
 .endr
 movw r14,r24
 movw r28,r20
 movw r24,r22
 cpi r24,2
 brne .Lfpk_nonempty
 tst r25
 brne .Lfpk_nonempty
 clr r24
 rjmp .Lfpk_return
'''
    return (prefix + body + '.size PO_NativeStreamingForeground_Normalize,.-PO_NativeStreamingForeground_Normalize\n').replace('.Lfpk', '.Lsnorm')


def generate(out, sources, bind):
    def change(text, old, new):
        assert text.count(old) == 1, (old, text.count(old))
        return text.replace(old, new)

    def write(name, text):
        path = out / name
        path.write_text(text)
        bind(path)
        return path

    result = []
    selected = set()
    for source in sources:
        replacement = None
        if source.name == 'NativeFusedEventsFullFight.c':
            selected.add('full')
            text = bind(source).decode()
            text = change(text, '#include "NativeReusedFight.h"', '#include "NativeStreamingForeground.h"')
            text = change(text, '''        const u8 *p=s->foreground->rows+(u16)s->rows*3;row->id=p[0]|((u16)p[1]<<8);row->x=p[2];return 1;''',
                          '        return PO_NativeStreamingForeground_Row(s,y,row);')
            text = change(text, 'PO_NativeForegroundSRAM_Fill(j->index,j->source,j->work,j->capacity,j->foreground,commands->sources)',
                          'PO_NativeStreamingForeground_Init(j)')
            text = change(text, '!j->foreground->valid || j->foreground->epoch!=epoch',
                          'j->foreground->valid!=PO_STREAM_FG_ABI || j->foreground->epoch!=epoch')
            replacement = write('NativeStreamingFullFight.c', text)
        elif source.name == 'NativeDeltaFight.c':
            selected.add('partial')
            text = bind(source).decode()
            assert text.count('#include "NativeReusedFight.h"') == 2
            text = text.replace('#include "NativeReusedFight.h"', '#include "NativeStreamingForeground.h"', 1)
            text = change(text, 'v->rows=i;const u8 *p=v->foreground->rows+(u16)i*3;row->id=p[0]|((u16)p[1]<<8);row->x=p[2];return 1;',
                          'v->rows=i;return PO_NativeStreamingForeground_Row(v,y,row);')
            text = change(text, 'PO_NativeForegroundSRAM_Patch(j->index,j->source,j->work,j->capacity,j->foreground,s->catalog,s->mask)',
                          'PO_NativeStreamingForeground_Init(j)')
            replacement = write('NativeStreamingPatchedFight.c', text)
        elif source.name == 'FusedNativeGroupForegroundMemo.s':
            selected.add('memo')
            text = bind(source).decode()
            text = change(text, ' call PO_NativeFieldForeground\n', ' call PO_NativeStreamingForeground_FullKey\n')
            replacement = write('NativeStreamingGroupForegroundMemo.s', text)
        elif source.name == 'NativeFightRowsSparse.s':
            selected.add('rows')
            body = bind(out / 'NativeFightRowsSparseBase.inc').decode()
            body = change(body, '.Lgroup_cache_installed:\n', '''.Lgroup_cache_installed:
 /* Glyph load owns0..33 until here. Install this row's FG arena only after
  * classification; no persistent pointer survives in glyph scratch. */
 ldd r30,Y+54
 ldd r31,Y+55
 ldd r26,Z+2
 ldd r27,Z+3
 movw r30,r26
 ld r26,Z+
 ld r27,Z
 movw r30,r6
 std Z+18,r26
 std Z+19,r27
''')
            write('NativeFightRowsStreamingBase.inc', body)
            wrapper = change(bind(source).decode(), 'NativeFightRowsSparseBase.inc', 'NativeFightRowsStreamingBase.inc')
            replacement = write('NativeFightRowsStreaming.s', wrapper)
        elif source.name == 'NativeImmutableSnapshotVisit.s':
            selected.add('partial_callback')
            text = bind(source).decode()
            start = text.index(' std Z+5,r22\n')
            end = text.index('.Lsv_emit:\n', start)
            text = text[:start] + ''' std Z+5,r22
 /* Original phase0 admission above is unchanged. Tail-call the explicit
  * streaming arena consumer instead of reading a144x3 foreground table. */
 movw r20,r18
 subi r22,-80
 jmp PO_NativeStreamingForeground_Row
''' + text[end:]
            replacement = write('NativeStreamingSnapshotVisit.s', text)
        result.append(replacement or source)
    assert selected == {'full', 'partial', 'memo', 'rows', 'partial_callback'}, selected
    norm = write('NativeStreamingNormalize.s', normalize(bind(ROOT / 'src/NativeForegroundPreparedKey.s').decode()))
    for path in (Path(__file__), ROOT / 'src/NativeStreamingForeground.h',
                 ROOT / 'src/NativeStreamingForeground.c', ROOT / 'src/NativeStreamingForegroundRow.s'):
        bind(path)
    return result + [norm, ROOT / 'src/NativeStreamingForeground.c', ROOT / 'src/NativeStreamingForegroundRow.s']
