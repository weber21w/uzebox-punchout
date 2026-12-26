#!/usr/bin/env python3
"""Exhaust the historical semantic row corpus in all three pair alignments."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from native_pair_row_v140 import encode, decode, semantic_row

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-pair-row-corpus-v140.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    old = json.loads(bind(ROOT / 'build/native-framebuffer-palette-v47/validation.json'))
    assert old['passed']
    profiles = [];digest = hashlib.sha256();total = 0;aliases = 0;size_hist = Counter()
    for match in range(14):
        path = ROOT / f'build/native-framebuffer-palette-v47/paired-rows-{match:02}.bin'
        raw = bind(path, old['source_bindings'][str(path)])
        meta = json.loads(bind(ROOT / f'build/native-palette-hash-v48/palette-{match:02}.json'))
        colors = [tuple(c) for c in meta['colors']];blue = old['cases'][match]['blue']
        count = len(raw) // 448;assert count == old['cases'][match]['unique_paired_rows'] and len(raw) == count * 448
        max_packet = 0;worst = None;by_phase = [Counter() for _ in range(3)]
        nibble_hist = Counter();selected = {(i * (count - 1) // 15, i % 3) for i in range(16)}
        for index in range(count):
            source = raw[index * 448:(index + 1) * 448]
            used = set(zip(source[:224], source[224:]))
            alias = any(a != b and a[0] == b[0] and a[1] != b[1] for a in used for b in used)
            aliases += alias
            for phase in range(3):
                row, ordered = semantic_row(source, colors, blue, phase)
                packet = encode(row);expanded = decode(packet)
                assert expanded == row and ordered[0] == (blue, blue)
                indices = []
                for pair, value in enumerate(expanded):
                    a, b = value & 15, value >> 4
                    indices.extend((a, b) if pair % 2 == 0 else (b, a))
                expected = [(blue, blue)] * 8 + list(zip(source[:224], source[224:])) + [(blue, blue)] * 10
                expected = expected[phase:phase + 240]
                # Recover BOTH original channels from each retained semantic ID.
                assert [ordered[value] for value in indices] == expected
                by_phase[phase][len(packet)] += 1;size_hist[len(packet)] += 1
                if len(packet) < 120:
                    for mask in packet[:15]:nibble_hist[mask & 15] += 1;nibble_hist[mask >> 4] += 1
                if len(packet) > max_packet:
                    max_packet = len(packet);worst = [index, phase]
                digest.update(bytes((match, phase, len(packet))));digest.update(packet)
                total += 1
                if index in {i * (count - 1) // 15 for i in range(16)}:
                    selected.add((index, phase))
        assert worst is not None;selected.add(tuple(worst))
        profiles.append(dict(match=match, unique_rows=count, phase_cases=count * 3,
                             maximum_packet_bytes=max_packet, worst=worst,
                             sizes_by_phase=[dict(sorted(h.items())) for h in by_phase],
                             nonzero_pair_nibble_masks=dict(sorted(nibble_hist.items())),
                             AVR_samples=[list(v) for v in sorted(selected)]))
        print('PASS historical paired-row phases', match, count * 3, 'max packet', max_packet, flush=True)
    assert total == 197130
    for name in ('native_pair_row_v140.py', 'generate_native_pair_raster_v139.py', Path(__file__).name):
        bind(ROOT / 'tools' / name)
    for path, h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    value = dict(passed=True, component_only=True, historical_unique_rows=total // 3,
                 all_three_alignment_cases=total, normal_tired_exact=True,
                 unique_rows_with_normal_color_aliases=aliases,
                 maximum_packet_bytes=max(size_hist), sizes=dict(sorted(size_hist.items())), profiles=profiles,
                 raw120_fallback_preserves_dense_rows=True,
                 historical_fixture_not_complete_current_game_coverage=True,
                 live_producer_verified=False, full_application_fit_verified=False,
                 field469_verified=False, whole_bout_pacing_verified=False,
                 ship_eligible=False, goal_complete=False, result_sha256=digest.hexdigest(), source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS paired corpus', total, 'phases; max', max(size_hist), 'bytes', flush=True)


if __name__ == '__main__':main()
