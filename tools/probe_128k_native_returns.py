"""Measure lossless later-round NES video state for a resident 128 KiB player."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from capture_round_returns import capture
from compressed_pickle import load
from native_intro_prototype import REGS, canonical, ci, flipped, restore, zero_pack, zero_unpack
from probe_128k_round_buffers import ROOT
from resident_deflate import pack as deflate
from resident_lz import _convert, unpack

STATE_BYTES = 2345
CAPACITY = 131072


def capture_states(match, round_number, oracle):
    states = []

    def snapshot(tick, memory):
        raw = (bytes(memory.ppu[0x2000:0x2800]) + bytes(memory[0x200:0x300]) +
               bytes(memory[0x480:0x4A0]) + bytes(memory[address] for address in REGS))
        assert len(raw) == STATE_BYTES
        states.append((tick, raw))

    initial = None if oracle['synthetic_entry'] else ci.capture_native(match)['handoff_ram']
    candidate = capture(match, round_number, initial, on_frame=snapshot)
    for key in ('frames', 'duration', 'clock_start', 'audio', 'handoff_ram'):
        assert candidate[key] == oracle[key], (match, round_number, key)
    return states


def encode_states(states):
    used = set()
    original_pattern = ci.pattern

    def record(bank, tile, row):
        used.add((bank, tile))
        return original_pattern(bank, tile, row)

    try:
        ci.pattern = record
        for _, raw in states:
            ci.render(restore(raw))
    finally:
        ci.pattern = original_pattern

    tiles = {}
    for bank, tile in sorted(used):
        address = bank * 4096 + tile * 16
        tiles[(bank, tile)] = canonical(ci.chr_rom[address:address + 16])
    patterns = sorted({pattern for pattern, _ in tiles.values()})
    indices = {pattern: i for i, pattern in enumerate(patterns)}
    dictionary = b''.join(patterns)
    lookup = b''.join(struct.pack('<HH', bank * 256 + tile, indices[pattern] | (flags << 14))
                      for (bank, tile), (pattern, flags) in tiles.items())

    previous = bytes(STATE_BYTES)
    delta = bytearray()
    for _, state in states:
        delta.extend(value ^ old for value, old in zip(state, previous))
        previous = state
    sparse = zero_pack(delta)
    options = []
    for bits in range(9, 15):
        encoded = _convert(deflate(sparse, bits))
        options.append((len(encoded) + (1 << bits), bits, encoded))
    _, bits, encoded = min(options)
    return dictionary, lookup, encoded, len(sparse), 1 << bits


def check_replay(dictionary, lookup, encoded, sparse_bytes, states, oracle):
    entries = dict(struct.iter_unpack('<HH', lookup))

    def pixel_pattern(bank, tile, row):
        entry = entries[bank * 256 + tile]
        address = (entry & 16383) * 16
        pattern = flipped(dictionary[address:address + 16], entry >> 14)
        return bytes(((pattern[row] >> bit) & 1) | (((pattern[row + 8] >> bit) & 1) << 1)
                     for bit in range(7, -1, -1))

    delta = zero_unpack(unpack(encoded, sparse_bytes))
    assert len(delta) == len(states) * STATE_BYTES
    assert len(oracle['frames']) == len(states) + 1
    previous = bytes(STATE_BYTES)
    original_pattern = ci.pattern
    try:
        ci.pattern = pixel_pattern
        for i, ((time, expected), (capture_time, rgb)) in enumerate(zip(states, oracle['frames'])):
            delta_start = i * STATE_BYTES
            previous = bytes(value ^ old for value, old in
                             zip(delta[delta_start:delta_start + STATE_BYTES], previous))
            assert previous == expected and time == capture_time
            assert ci.render(restore(previous)) == rgb, (i, time)
    finally:
        ci.pattern = original_pattern


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--movie-report', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--matches', type=int, nargs='+', choices=range(14), default=(11,))
    args = parser.parse_args()
    movies = json.loads(args.movie_report.read_text())
    release_hash = hashlib.sha256((ROOT / 'default/PUNCHOUT.UZE').read_bytes()).hexdigest()
    assert movies['cartridge_sha256'] == release_hash
    by_match_round = {(item['match'], item['round']): item for item in movies['results']}
    results = []
    for match in args.matches:
        for round_number in (2, 3):
            path = ROOT / 'build/complete-round-returns' / f'm{match:02}-r{round_number}.bin'
            oracle = load(path)
            states = capture_states(match, round_number, oracle)
            dictionary, lookup, encoded, sparse_bytes, window = encode_states(states)
            check_replay(dictionary, lookup, encoded, sparse_bytes, states, oracle)
            movie = by_match_round[match, round_number]
            # Keep the tested cropped buffers, row table, and current audio.
            # This is a dense estimate before compositor, alignment and fight
            # expansion scratch. The measured state player does not run on AVR.
            costs = dict(state_stream=len(encoded), state_history=window, state_workspace=STATE_BYTES,
                         tile_dictionary=len(dictionary), tile_lookup=len(lookup),
                         event_timing=2 * (len(states) + 1), audio=movie['audio_bytes'],
                         buffers=movie['framebuffer_bytes'], row_table=movie['row_table_bytes'],
                         palette=768, header=64, packed_fight_and_crowd=movie['packed_fight_and_crowd'])
            total = sum(costs.values())
            result = dict(match=match, round=round_number, frames=len(states),
                          original_handoff_field=oracle['duration'] - states[0][0],
                          native_capture_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                          costs=costs, dense_bytes=total, dense_headroom=CAPACITY-total)
            results.append(result)
            print(json.dumps(result), flush=True)
    args.report.write_text(json.dumps(dict(cartridge_sha256=release_hash, results=results), indent=2) + '\n')


if __name__ == '__main__':
    main()
