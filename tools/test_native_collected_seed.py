#!/usr/bin/env python3
"""Run original seed/IRQ tests on the final single-part collected images.

Two old malformed fixtures assumed the shipped seed had multiple parts.
Keep the same format-rejection cases, constructing a genuine two-part
fixture for overlapping parts rather than mutating ignored directory bytes.
"""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_video_seed.py';source=base.read_text()
    for old,new in (("('short-total', DIRECTORY+16, struct.pack('<H', 127))", "('short-total', DIRECTORY+11, struct.pack('<H', 291))"),
                    ("bad('overlapping-parts', DIRECTORY+13, (first_at+1).to_bytes(3, 'little'))", "bad('overlapping-parts', DIRECTORY+13, (0x11001).to_bytes(3, 'little'), image=relocated(valid, (128, 164)))"),
                    ('    for path, digest in bindings.items():', "    bind(ROOT/'tools/test_native_collected_seed.py')\n    for path, digest in bindings.items():")):
        assert source.count(old)==1,old;source=source.replace(old,new)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
