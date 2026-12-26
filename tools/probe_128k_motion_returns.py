"""Test whether motion copies can replace captured round-return pixel patches."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from build_bout_intros import changes
from probe_128k_round_buffers import (
    CAPACITY, HUD_ROWS, ROOT, WIDTH, original_frames, resource,
)
from resident_deflate import pack as deflate
from resident_lz import _convert, unpack

TILE_HEIGHT = 8
TILE_WIDTH = 4
COLUMNS = WIDTH // TILE_WIDTH
COPY_ABSOLUTE = 254
LITERAL = 255
HEADER_BYTES = 64


def tile_rows(pixels):
    return np.frombuffer(pixels[HUD_ROWS * WIDTH:], dtype=np.uint8).reshape(-1, WIDTH)


def tile_grid(pixels):
    rows = tile_rows(pixels)
    return rows.reshape(-1, TILE_HEIGHT, COLUMNS, TILE_WIDTH).transpose(0, 2, 1, 3).copy().reshape(
        -1, TILE_HEIGHT * TILE_WIDTH)


def addresses(pixels):
    rows = tile_rows(pixels)
    tiles = np.lib.stride_tricks.sliding_window_view(rows, (TILE_HEIGHT, TILE_WIDTH))
    width = tiles.shape[1]
    result = {}
    for index, tile in enumerate(tiles.copy().reshape(-1, TILE_HEIGHT * TILE_WIDTH)):
        y, x = divmod(index, width)
        address = (y + HUD_ROWS) * WIDTH + x
        result.setdefault(tile.tobytes(), []).append(address)
    return result


def destination(tile):
    y, x = divmod(tile, COLUMNS)
    return (HUD_ROWS + y * TILE_HEIGHT) * WIDTH + x * TILE_WIDTH


def add_patches(stream, old, new):
    spans = list(changes(old, new))
    stream.extend(struct.pack('<H', len(spans)))
    for address, data in spans:
        stream.extend(struct.pack('<HB', address, len(data)))
        stream.extend(data)


def encode(frames, handoff):
    stream = bytearray()
    stats = []
    for i, (due, pixels, palette) in enumerate(frames[1:], 1):
        _, front, front_palette = frames[i - 1]
        _, back, _ = frames[max(0, i - 2)]
        current_tiles = tile_grid(pixels)
        changed = np.flatnonzero(np.any(current_tiles != tile_grid(back), axis=1))
        candidates = addresses(front)
        stream.extend(struct.pack('<HH', due, len(changed)))
        previous = -1
        copies = 0
        for tile in map(int, changed):
            delta = tile - previous
            previous = tile
            if delta < 255:
                stream.append(delta)
            else:
                stream.extend(struct.pack('<BH', 255, delta))
            block = current_tiles[tile].tobytes()
            target = destination(tile)
            options = candidates.get(block)
            if not options:
                stream.append(LITERAL)
                stream.extend(block)
                continue
            # Prefer the short displacement form without spending runtime on
            # motion search. Both forms refer to the immutable front buffer.
            at = min(options, key=lambda address: abs(address - target))
            delta = at - target
            if -127 <= delta <= 126:
                stream.append(delta + 127)
            else:
                stream.extend(struct.pack('<BH', COPY_ABSOLUTE, at))
            copies += 1
        add_patches(stream, back[:HUD_ROWS * WIDTH], pixels[:HUD_ROWS * WIDTH])
        add_patches(stream, front_palette, palette)
        stats.append(dict(field=due, fields_since_previous=due - frames[i - 1][0],
                          tile_writes=len(changed), copies=copies))
    stream.extend(struct.pack('<H', handoff))
    return bytes(stream), stats


def replay(stream, frames, handoff):
    cursor = 0
    buffers = [bytearray(frames[0][1]), bytearray(frames[0][1])]
    palette = bytearray(frames[0][2])
    for i, (due, expected, colors) in enumerate(frames[1:], 1):
        front = buffers[(i - 1) & 1]
        back = buffers[i & 1]
        field, count = struct.unpack_from('<HH', stream, cursor)
        assert field == due
        cursor += 4
        tile = -1
        for _ in range(count):
            delta = stream[cursor]
            cursor += 1
            if delta == 255:
                delta = struct.unpack_from('<H', stream, cursor)[0]
                cursor += 2
            assert delta
            tile += delta
            target = destination(tile)
            assert target + (TILE_HEIGHT - 1) * WIDTH + TILE_WIDTH <= len(back)
            operation = stream[cursor]
            cursor += 1
            if operation == LITERAL:
                size = TILE_HEIGHT * TILE_WIDTH
                block = stream[cursor:cursor + size]
                cursor += size
            else:
                if operation == COPY_ABSOLUTE:
                    source = struct.unpack_from('<H', stream, cursor)[0]
                    cursor += 2
                else:
                    source = target + operation - 127
                assert source >= HUD_ROWS * WIDTH and source % WIDTH <= WIDTH - TILE_WIDTH
                assert source + (TILE_HEIGHT - 1) * WIDTH + TILE_WIDTH <= len(front)
                block = b''.join(front[source + y * WIDTH:source + y * WIDTH + TILE_WIDTH]
                                 for y in range(TILE_HEIGHT))
            for row in range(TILE_HEIGHT):
                address = target + row * WIDTH
                back[address:address + TILE_WIDTH] = block[row * TILE_WIDTH:(row + 1) * TILE_WIDTH]
        visible = set(front)
        for target, limit in ((back, HUD_ROWS * WIDTH), (palette, len(palette))):
            count = struct.unpack_from('<H', stream, cursor)[0]
            cursor += 2
            for _ in range(count):
                address, size = struct.unpack_from('<HB', stream, cursor)
                cursor += 3
                data = stream[cursor:cursor + size]
                cursor += size
                assert address + size <= limit
                if target is palette:
                    assert all((address + j) % 256 not in visible or palette[address + j] == value
                               for j, value in enumerate(data))
                target[address:address + size] = data
        assert back == expected and palette == colors, (i, due)
    assert stream[cursor:] == struct.pack('<H', handoff)


def probe(cartridge, match, round_number, old):
    bundle = resource(cartridge, match + (53 if round_number == 2 else 67))
    coach = struct.unpack_from('<I', bundle, 4)[0]
    frames, handoff = original_frames(bundle[coach:])
    stream, stats = encode(frames, handoff)
    options = []
    for bits in range(9, 15):
        packed = _convert(deflate(stream, bits))
        options.append((len(packed) + (1 << bits), packed, 1 << bits))
    _, packed, history = min(options)
    replay(unpack(packed, len(stream)), frames, handoff)
    # The command replay uses full buffers. Cropped runtime storage is an
    # estimate and would have to translate both ends of each motion copy.
    movie_bytes = (len(packed) + history + old['framebuffer_bytes'] + old['row_table_bytes']
                   + old['audio_bytes'] + len(frames[0][2]) + HEADER_BYTES)
    combined = movie_bytes + old['packed_fight_and_crowd']
    return dict(match=match, round=round_number, frames=len(frames), handoff_field=handoff,
                packed_bytes=len(packed), history_bytes=history,
                movie_bytes_with_cropped_buffers=movie_bytes,
                movie_bytes_saved=old['probe_movie_bytes'] - movie_bytes,
                combined_bytes_before_expansion=combined, margin_before_expansion=CAPACITY - combined,
                peak_tile_writes=max(s['tile_writes'] for s in stats),
                peak_tile_writes_within_one_field=max((s['tile_writes'] for s in stats
                                                       if s['fields_since_previous'] == 1), default=0),
                motion_copies=sum(s['copies'] for s in stats),
                tile_writes=sum(s['tile_writes'] for s in stats))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--movie-report', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--matches', type=int, nargs='+', choices=range(14), default=(0, 11, 13))
    args = parser.parse_args()
    cartridge = (ROOT / 'default/PUNCHOUT.UZE').read_bytes()
    digest = hashlib.sha256(cartridge).hexdigest()
    baseline = json.loads(args.movie_report.read_text())
    assert baseline['cartridge_sha256'] == digest
    old = {(r['match'], r['round']): r for r in baseline['results']}
    results = []
    for match in args.matches:
        for round_number in (2, 3):
            result = probe(cartridge, match, round_number, old[match, round_number])
            results.append(result)
            print(json.dumps(result), flush=True)
    args.report.write_text(json.dumps(dict(cartridge_sha256=digest, results=results), indent=2) + '\n')


if __name__ == '__main__':
    main()
