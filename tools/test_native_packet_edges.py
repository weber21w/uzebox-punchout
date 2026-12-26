#!/usr/bin/env python3
"""Exercise packet-raster short fields, SPI boundaries and mixer branches."""
import argparse
import hashlib
import json
from pathlib import Path
import random

from test_native_packet_raster import NATIVE, ROOT, execute, load


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raster', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    rng = random.Random(0x4694703)
    _, symbols = load(NATIVE/'Playable.elf')
    cases = []
    for value in (0, 255, 128):
        state = {n:value for n in symbols if n.startswith('Apu')}
        state.update(po_pcm=93, po_pcm_div=1, po_pcm_read=75)
        for mode in (0, 1):
            colors = bytes(rng.randrange(256) for _ in range(32))
            palette = bytes(rng.randrange(256) for _ in range(768))
            blue = colors[mode*16]
            for phase in range(3):
                for count in (1, 2):
                    keys = [rng.randrange(4096), rng.randrange(4096)]
                    codes = bytes((240, 241, 0, 239))*20
                    packet = bytes((phase | 8,)) + b''.join(k.to_bytes(2, 'little') for k in keys) + codes
                    decoded = [tuple(palette[page*256+c] for page in range(3)) for c in range(256)]
                    for slot, key in enumerate(keys):
                        decoded[240+slot] = tuple(colors[mode*16+((key>>(page*4))&15)] for page in range(3))
                    expected = ([blue]*phase + [v for c in codes for v in decoded[c]])[:240] + [0]
                    # One case ends on the final physical byte; the other crosses
                    # the 64 KiB bank boundary within its first row.
                    base = 131072-85 if count == 1 else 65536-17
                    packets = [packet]*count
                    actual = execute(a.raster/'packet', packets, palette, colors, mode, blue, state, base)
                    reference = execute(a.raster/'reference', packets, palette, colors, mode, blue, state, 0, True)
                    assert [v for _, v in actual['video']] == expected*count
                    assert [c for c, _ in actual['video']] == [c for c, _ in reference['video']]
                    assert actual['sync'] == reference['sync'] and actual['audio'] == reference['audio']
                    cases.append(dict(mixer_initial_byte=value, tired=bool(mode), phase=phase,
                                      rows=count, SPI_base=base, physical_stack_bytes=actual['stack'],
                                      minimum_SPI_read_gap=actual['read_gap'],
                                      minimum_SPI_write_gap=actual['write_gap']))
    bindings = {}
    for path in (Path(__file__), ROOT/'tools/test_native_packet_raster.py',
                 ROOT/'tools/pose_avr_test_cpu.py', ROOT/'src/native_packet_raster.inc',
                 *(a.raster/v/n for v in ('packet','reference') for n in ('raster.elf','raster.bin'))):
        bindings[str(path.resolve())] = hashlib.sha256(path.read_bytes()).hexdigest()
    result = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
                  pixel_sync_audio_timing_exact=True, no_SPI_overread=True,
                  cases=cases, source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result, indent=2)+'\n')
    print('PASS',len(cases),'edge cases',flush=True)


if __name__ == '__main__':
    main()
