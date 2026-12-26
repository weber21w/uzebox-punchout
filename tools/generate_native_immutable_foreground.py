"""Explicit PN54 factory; FG64 data and decoding remain unchanged."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def generate():
    s=(ROOT/'src/PunchOutNativeForegroundFixed.c').read_text()
    before='word(raw+2)!=0x3235';assert s.count(before)==1
    s=s.replace(before,'word(raw+2)!=0x3435')
    before='u8 PO_NativeForegroundFixed_Init(';assert s.count(before)==1
    return '/* Derived PN54 foreground factory; PN52 rejected. */\n'+s.replace(before,'u8 PO_NativeForegroundImmutable_Init(')
