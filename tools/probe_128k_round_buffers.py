"""Pack and replay cropped buffers using the shipped later-round graphics.

This is a storage and host replay probe. The AVR still needs cropped scanout
and a transition layout before this format can be used in a playable cartridge.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from compact_bout_intros import packed_length
from resident_deflate import pack as deflate
from resident_lz import _convert, unpack
from round_return_stream import commands

ROOT = Path(__file__).resolve().parents[1]
SECTOR = 512
DIRECTORY = 121 * SECTOR
ROWS = 192
WIDTH = 80
HUD_ROWS = 16
BUFFER_BYTES = ROWS * WIDTH
BACK_OFFSET = 16384
PALETTE_BYTES = 768
PALETTE_FLAG = 0x8000
CAPACITY = 128 * 1024
ROW = struct.Struct('<HHBBB')
HEADER = struct.Struct('<4s6HI5s')


def resource(cartridge, number):
    sector, count = struct.unpack_from('<HH', cartridge, DIRECTORY + 8 + number * 4)
    assert sector >= 122 and count
    blob = cartridge[sector * SECTOR:(sector + count) * SECTOR]
    assert len(blob) == count * SECTOR
    return blob


def original_frames(movie):
    assert movie[:4] == b'PSC2' and movie[260:264] == b'DBR4'
    pixels = bytearray(movie[1280:1280 + BACK_OFFSET + BUFFER_BYTES])
    palette = bytearray(movie[512:1280])
    front = 0
    assert pixels[:BUFFER_BYTES] == pixels[BACK_OFFSET:]
    frames = [(0, bytes(pixels[:BUFFER_BYTES]), bytes(palette))]
    for due, address, data in commands(movie):
        if address == 65534:
            assert due >= frames[-1][0]
            return frames, due
        if address == 65531:
            front ^= BACK_OFFSET
            frames.append((due, bytes(pixels[front:front + BUFFER_BYTES]), bytes(palette)))
        elif address & PALETTE_FLAG:
            address &= ~PALETTE_FLAG
            palette[address:address + len(data)] = data
        else:
            assert address + len(data) <= front or address >= front + BUFFER_BYTES
            pixels[address:address + len(data)] = data
    raise ValueError('Missing fight handoff')


def crop_frames(frames):
    pixels = np.frombuffer(b''.join(frame[1] for frame in frames), dtype=np.uint8)
    pixels = pixels.reshape(len(frames), ROWS, WIDTH)
    palettes = np.frombuffer(b''.join(frame[2] for frame in frames), dtype=np.uint8)
    palettes = palettes.reshape(len(frames), 3, 256)
    layout = []
    layer = bytearray()
    for y in range(ROWS):
        row = pixels[:, y]
        margin = int(row[0, 0])
        margin_colors = palettes[:, :, margin]
        left, count = 0, WIDTH
        if y >= HUD_ROWS and np.all(margin_colors == margin_colors[:, :1]):
            used = np.flatnonzero(np.any(row != margin, axis=0))
            if len(used):
                left, count = int(used[0]), int(used[-1] - used[0] + 1)
            else:
                count = 1
        # The raster reads geometry and pixels in a single SPI transaction.
        # Both buffers keep identical row offsets, even for invariant rows.
        layer.extend((left, count, margin))
        offset = len(layer)
        layer += row[0, left:left + count].tobytes()
        layout.append((offset, left, count, margin))
    layer_bytes = len(layer)
    rows = [(offset, offset + layer_bytes, left, count, margin)
            for offset, left, count, margin in layout]
    return rows, bytes(layer) * 2


def write_cropped_patch(rows, state, address, data, hidden):
    layer, offset = divmod(address, BACK_OFFSET)
    assert layer == hidden and offset + len(data) <= BUFFER_BYTES
    cursor = 0
    while cursor < len(data):
        y, x = divmod(offset, WIDTH)
        row = rows[y]
        left, count, margin = row[2:]
        length = min(WIDTH - x, len(data) - cursor)
        patch = data[cursor:cursor + length]
        first = min(length, max(0, left - x))
        end = min(length, max(0, left + count - x))
        # Only a solid margin can be omitted, even if the original patch
        # happened to coalesce it with changed pixels in a neighboring row.
        assert patch[:first] == bytes([margin]) * first
        assert patch[end:] == bytes([margin]) * (length - end)
        if first < end:
            at = row[layer] + x + first - left
            state[at:at + end - first] = patch[first:end]
        offset += length
        cursor += length


def replay(blob, frames, expected_handoff, expected_audio, expected_clock):
    magic, row_count, buffer_bytes, audio_bytes, packed_bytes, window, commits, decoded_bytes, clock = HEADER.unpack_from(blob)
    assert magic == b'RBP1' and row_count == ROWS and clock == expected_clock
    assert commits == len(frames) - 1 and window in (512, 1024, 2048, 4096, 8192, 16384)
    at = HEADER.size
    rows = list(ROW.iter_unpack(blob[at:at + ROW.size * row_count]))
    at += ROW.size * row_count
    for front, back, left, count, _ in rows:
        assert 0 < count <= WIDTH - left
        assert max(front, back) + count <= buffer_bytes
    palette = bytearray(blob[at:at + PALETTE_BYTES])
    at += PALETTE_BYTES
    state = bytearray(blob[at:at + buffer_bytes])
    at += buffer_bytes
    for front, back, left, count, margin in rows:
        assert state[front - 3:front] == state[back - 3:back] == bytes((left, count, margin))
    assert blob[at:at + audio_bytes] == expected_audio
    at += audio_bytes
    assert len(blob) == at + packed_bytes
    stream = unpack(blob[at:], decoded_bytes)

    active = 0
    cursor = 0

    def render():
        return b''.join(bytes([margin]) * left + state[row[active]:row[active] + count]
                        + bytes([margin]) * (WIDTH - left - count)
                        for row in rows for left, count, margin in (row[2:],))

    assert render() == frames[0][1] and palette == frames[0][2]
    for due, expected, colors in frames[1:]:
        assert struct.unpack_from('<H', stream, cursor)[0] == due
        cursor += 2
        previous_end = 0
        visible = set(render())
        while stream[cursor]:
            size, delta = struct.unpack_from('<BH', stream, cursor)
            assert size != 255
            cursor += 3
            address = (previous_end + delta) & 65535
            data = stream[cursor:cursor + size]
            cursor += size
            previous_end = address + size
            if address & PALETTE_FLAG:
                address &= ~PALETTE_FLAG
                assert all((address + index) % 256 not in visible or palette[address + index] == value
                           for index, value in enumerate(data))
                palette[address:address + size] = data
            else:
                write_cropped_patch(rows, state, address, data, active ^ 1)
        cursor += 1
        active ^= 1
        # Comparing the indices and palette is stronger than comparing RGB.
        assert render() == expected and palette == colors
    assert stream[cursor:cursor + 3] == struct.pack('<HB', expected_handoff, 255)
    assert not any(stream[cursor + 3:])


def build(movie, crowd_bytes):
    frames, handoff = original_frames(movie)
    rows, buffers = crop_frames(frames)
    start = struct.unpack_from('<H', movie, 256)[0]
    audio_start = struct.unpack_from('<H', movie, 8)[0]
    audio = movie[audio_start:start]
    clock = movie[272:277]
    old_history, old_window = struct.unpack_from('<H6xH', movie, 258)
    old_decoded = struct.unpack_from('<H', movie, 270)[0] * 256
    old_packed = packed_length(movie[start:], old_decoded)
    # Five history pages reuse the old scene header and palette in DBR4.
    old_extent = max(start + old_packed, 65536 + old_history + old_window - 1280)
    packed = movie[start:start + old_packed]
    window = old_window
    header = HEADER.pack(b'RBP1', len(rows), len(buffers), len(audio), len(packed),
                         window, len(frames) - 1, old_decoded, clock)
    blob = header + b''.join(ROW.pack(*row) for row in rows) + frames[0][2] + buffers + audio + packed
    replay(blob, frames, handoff, audio, clock)
    return blob, dict(
        frames=len(frames), handoff_field=handoff, pixel_bytes_checked=len(frames) * BUFFER_BYTES * 3,
        framebuffer_bytes=len(buffers), framebuffer_bytes_saved=2 * BUFFER_BYTES - len(buffers),
        row_headers=2 * 3 * len(rows), row_table_bytes=ROW.size * len(rows),
        packed_bytes=len(packed), history_bytes=window, audio_bytes=len(audio),
        original_movie_extent=old_extent, probe_movie_bytes=len(blob) + window,
        movie_bytes_saved=old_extent - len(blob) - window,
        margin_with_crowd=CAPACITY - len(blob) - window - crowd_bytes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cartridge', type=Path, default=ROOT / 'default/PUNCHOUT.UZE')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--matches', type=int, nargs='+', choices=range(14), default=range(14))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cartridge = args.cartridge.read_bytes()
    assert cartridge[DIRECTORY:DIRECTORY + 4] == b'PFB1'
    results = []
    for match in args.matches:
        crowd = resource(cartridge, 96 + match)
        fight = resource(cartridge, match) + crowd
        packed_fight = _convert(deflate(fight, 14))
        assert unpack(packed_fight, len(fight)) == fight
        for round_number, number in ((2, 53 + match), (3, 67 + match)):
            bundle = resource(cartridge, number)
            coach = struct.unpack_from('<I', bundle, 4)[0]
            movie = bundle[coach:]
            assert movie[-len(crowd):] == crowd
            blob, result = build(movie, len(crowd))
            (args.out / f'm{match:02}-r{round_number}.bin').write_bytes(blob)
            # The compressed fight includes the crowd bytes. This coexistence
            # bound omits the workspace and writes needed to expand it.
            combined = result['probe_movie_bytes'] + len(packed_fight)
            result.update(match=match, round=round_number,
                          packed_fight_and_crowd=len(packed_fight),
                          combined_bytes_before_expansion=combined,
                          combined_margin_before_expansion=CAPACITY - combined)
            results.append(result)
            print(json.dumps(result), flush=True)
    report = dict(cartridge_sha256=hashlib.sha256(cartridge).hexdigest(), results=results)
    (args.out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
