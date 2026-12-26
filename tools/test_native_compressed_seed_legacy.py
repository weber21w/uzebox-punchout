#!/usr/bin/env python3
"""Run the original full NV51 host/AVR/fault suite through the new reader."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    base=ROOT/'tools/test_native_video_seed.py';source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("manifest['passed'] and manifest['extension'] == 'NV51'", "manifest['passed'] and manifest['foreground_index'] == 'FG64'")
    replace("('PunchOutNativeVideoSeed.c',", "('NativeVideoSeedCompressed.c',")
    replace("format='NV51/VH50',", "format='NV51/VH50 through dual reader',compressed_reader_legacy_compatibility=True,")
    replace('    for path, digest in bindings.items():',
        "    for path in (ROOT/'tools/test_native_compressed_seed_legacy.py',ROOT/'src/PunchOutNativeVideoSeed.c',ROOT/'src/NativeVideoSeedCompressed.h'):bind(path)\n    for path, digest in bindings.items():")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))


if __name__=='__main__':main()
