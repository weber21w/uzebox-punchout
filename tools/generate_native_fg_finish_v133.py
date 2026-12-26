"""Select an owned-arena ASM finish only for the private streaming matcher."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    result, selected = [], False
    for source in sources:
        if source.name == 'NativeForegroundStreamFind.s':
            text = bind(source).decode()
            old = 'jmp PO_NativeForegroundFixed_Finish'
            assert text.count(old) == 1
            replacement = out / 'NativeForegroundStreamFinishFind.s'
            replacement.write_text(text.replace(old, 'jmp PO_NativeForegroundStream_Finish'))
            bind(replacement)
            result.append(replacement)
            selected = True
        else:
            result.append(source)
    assert selected
    finish = ROOT / 'src/NativeForegroundStreamFinish.s'
    bind(finish)
    bind(Path(__file__))
    return result + [finish]
