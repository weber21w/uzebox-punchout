"""Derive a private immutable-field matcher with coalesced bounded SPI key reads."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def matcher(text):
    def change(old, new):
        nonlocal text
        assert text.count(old) == 1, (old, text.count(old))
        text = text.replace(old, new)

    change(''' .rept 20
 push r1
 .endr
 in r28,_SFR_IO_ADDR(SPL)
 in r29,_SFR_IO_ADDR(SPH)
 adiw r28,1''', ''' /* Private output is arena+307. The owned unused span349..382 is
  * a32-byte read buffer plus2-byte vector pointer, disjoint from keys,
  * eight results and all live streaming metadata. No local allocation. */
 movw r28,r6
 adiw r28,42''')
    change(''' .rept 20
 pop r0
 .endr
''', '')
    text = text.replace('Y+16', 'Y+32').replace('Y+17', 'Y+33')
    old = ' ldi r18,16\n cp r15,r18\n'
    change(old, ' ldi r18,32\n cp r15,r18\n')
    text = text.replace('PO_NativeForegroundVector_Find', 'PO_NativeForegroundStream_Find')
    text = text.replace('PO_NativeForegroundVector_FinishChecked', 'PO_NativeForegroundFixed_Finish')
    return '''/* PRIVATE immutable-field continuation, not a public Find replacement.
 * Input/output/key/index lifetimes and disjoint arena432 are established by
 * Validate + streaming Init. Output MUST be arena+307; scratch349..382 is
 * owned staging. Complete key/catalog validation, original fixed decoder and
 * final atomic decode/epoch behavior remain. Production SPI is completed,
 * always-success physical IO. Header lengths stay checked before key reads.
 * Larger key chunks change transfer boundaries and may read unmatched key
 * tails; epoch interruption still fails closed. No persistent cache.
 */
''' + text


def generate(out, sources, bind):
    result, selected = [], set()
    for source in sources:
        if source.name == 'NativeForegroundVectorFind.s':
            replacement = out / 'NativeForegroundStreamFind.s'
            replacement.write_text(matcher(bind(source).decode()))
            bind(replacement)
            result.append(replacement)
            selected.add('matcher')
        elif source.name == 'NativeStreamingGroupedCoordinator.s':
            text = bind(source).decode()
            old = ' call PO_NativeForegroundVector_Find\n'
            assert text.count(old) == 1
            replacement = out / 'NativeStreamingCoalescedCoordinator.s'
            replacement.write_text(text.replace(old, ' call PO_NativeForegroundStream_Find\n'))
            bind(replacement)
            result.append(replacement)
            selected.add('caller')
        else:
            result.append(source)
    assert selected == {'matcher', 'caller'}, selected
    bind(Path(__file__))
    return result
