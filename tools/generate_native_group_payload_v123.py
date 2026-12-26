"""Replace only grouped expansion/payload helpers; keep the C graph resolver."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    original = ROOT / 'src/NativeIndependentGroup.c'
    text = bind(original).decode()
    start = text.index('/* Exact independently encoded record;')
    end = text.index('static u8 resolve(', start)
    declaration = '''/* Raw payload decoder is paired with NativeIndependentGroupPayload.s. */
extern u8 PO_NativeIndependent_GroupPayload(PO_NativeRowStorage*,u16,u8,u8,u8,PO_NativeRowProgram*);
'''
    text = text[:start] + declaration + text[end:]
    assert text.count('payload(s,') == 2
    text = text.replace('payload(s,', 'PO_NativeIndependent_GroupPayload(s,')
    path = out / 'NativeIndependentGroupWithPayloadASM.c'
    path.write_text(text)
    bind(path)
    bind(Path(__file__))
    bind(ROOT / 'src/NativeIndependentGroupPayload.s')
    return [path if p == original else p for p in sources] + [ROOT / 'src/NativeIndependentGroupPayload.s']
