"""Select PN54/NR54 explicitly; keep original PN52 reader unchanged as oracle."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def generate():
    source=(ROOT/'src/PunchOutNativeRowStorage.c').read_text()
    before='(direct?0x3235:0x3534)';assert source.count(before)==1
    return '/* Derived PN54/NR54 reader; PN52 is rejected. */\n'+source.replace(before,'(direct?0x3435:0x3534)')
