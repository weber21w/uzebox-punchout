#!/usr/bin/env python3
"""Select exact band-batched mapper with the unchanged v95 row pipeline."""
from pathlib import Path
from build_native_admission_stream_avr import variant as previous_variant,FONT,EDGE,REFEREE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=previous_variant(source)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    sources=[ROOT/'src/NativeFieldBands.s' if p.name=='NativeFieldAdmission.s' else p for p in sources]
    bind(ROOT/'src/NativeFieldBandBase.inc');bind(ROOT/'tools/generate_native_band_batch.py')
    bind(ROOT/'tools/build_native_band_stream_avr.py')
    compiler=subprocess.check_output''')
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),
        dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
