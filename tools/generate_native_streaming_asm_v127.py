"""Select assembly streaming coordination; retain v126 C reference untouched."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    result, selected = [], set()
    for source in sources:
        if source == ROOT / 'src/NativeStreamingForeground.c':
            selected.add('C')
            text = bind(source).decode()
            for name in ('RowSlow', 'FullKey'):
                old = 'PO_NativeStreamingForeground_' + name + '('
                assert text.count(old) == 1
                text = text.replace(old, 'PO_NativeStreamingForeground_' + name + 'CReferenceUnused(')
            replacement = out / 'NativeStreamingInit.c'
            replacement.write_text(text)
            bind(replacement)
            result.append(replacement)
        elif source == ROOT / 'src/NativeStreamingForegroundRow.s':
            selected.add('ASM')
            result.append(ROOT / 'src/NativeStreamingCoordinator.s')
        else:
            result.append(source)
    assert selected == {'C', 'ASM'}, selected
    bind(ROOT / 'src/NativeStreamingCoordinator.s')
    bind(Path(__file__))
    return result
