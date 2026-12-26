#!/usr/bin/env python3
"""Measure the direct raster's acquisition on every historical phase row."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from generate_native_mask_raster_v141 import receive_count
from native_pair_row_v140 import semantic_row, encode

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-mask-supply-v141.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    corpus = json.loads(bind(ROOT / 'build/native-pair-row-corpus-v140.json'));assert corpus['passed']
    for name, h in corpus['source_bindings'].items():bind(name, h)
    old = json.loads(bind(ROOT / 'build/native-framebuffer-palette-v47/validation.json'))
    profiles = [];hist = Counter();total = 0;worst = [];digest = hashlib.sha256()
    for profile in corpus['profiles']:
        match = profile['match'];raw = bind(ROOT / f'build/native-framebuffer-palette-v47/paired-rows-{match:02}.bin')
        colors = json.loads(bind(ROOT / f'build/native-palette-hash-v48/palette-{match:02}.json'))['colors']
        local = Counter();minimum = 77;where = None;short = 0
        for index in range(len(raw) // 448):
            for phase in range(3):
                row, _ = semantic_row(raw[index * 448:(index + 1) * 448], colors, old['cases'][match]['blue'], phase)
                packet = encode(row);assert len(packet) < 120
                got = receive_count(packet[:15]);local[got] += 1;hist[got] += 1;total += 1
                short += got < 53
                if got < minimum:
                    minimum = got;where = [index, phase]
                digest.update(bytes((match, phase, got, len(packet))));digest.update(packet[:15])
        profiles.append(dict(match=match, cases=sum(local.values()), minimum_received=minimum,
                             worst=where, rows_below_maximum_next_packet=short, histogram=dict(sorted(local.items()))))
        worst.append([match, *where])
        print('PASS direct raster acquisition', match, 'min', minimum, 'below53', short, flush=True)
    assert total == 197130
    for name in ('generate_native_mask_raster_v141.py', Path(__file__).name):bind(ROOT / 'tools' / name)
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    value = dict(passed=True, component_only=True, historical_phase_rows=total,
                 minimum_received=min(hist), maximum_received=max(hist), maximum_historical_packet=53,
                 rows_below_maximum_next_packet=sum(p['rows_below_maximum_next_packet'] for p in profiles),
                 profiles=profiles, worst_rows_for_AVR=worst, histogram=dict(sorted(hist.items())),
                 received_bytes_are_variable=True, continuous_FIFO_or_capped_read_protocol_implemented=False,
                 source_rows_from_historical_host_fixture=True, full_current_graphics_coverage=False,
                 live_next_row_supply_verified=False, whole_bout_pacing_verified=False, field469_verified=False,
                 production_selected=False, ship_eligible=False, goal_complete=False,
                 result_sha256=digest.hexdigest(), source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS full historical acquisition', total, 'min', min(hist), 'max', max(hist), flush=True)


if __name__ == '__main__':main()
