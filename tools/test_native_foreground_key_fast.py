#!/usr/bin/env python3
"""Exercise full-buffer single-pass keying with the original semantic suite."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_foreground_key.py';source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("assembly = ROOT/'src/NativeForegroundKey.s'", "assembly = ROOT/'src/NativeForegroundKeyFast.s'")
    replace("        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c'", "        if path.suffix=='.s':extra=[*extra,'-x','assembler-with-cpp']\n        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c'")
    replace("assembly_saved_register_bytes=11", "assembly_saved_register_bytes=12,full_buffer_single_pass=True")
    replace("for path, digest in bindings.items():", "for path in (ROOT/'tools/test_native_foreground_key_fast.py',ROOT/'tools/test_native_foreground_key.py',ROOT/'src/NativeForegroundKey.s'):bind(path)\n    for path, digest in bindings.items():")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))

if __name__=='__main__':main()
