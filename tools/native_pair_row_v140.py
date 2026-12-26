"""Lossless absolute paired-row codec; no restrictive packet-size admission."""
from generate_native_pair_raster_v139 import encode as pairs


def encode(row):
    row = bytes(row)
    if len(row) != 120:raise ValueError('paired row must contain120 bytes')
    mask = bytearray(15);literal = bytearray()
    for i, value in enumerate(row):
        if value:
            mask[i >> 3] |= 1 << (i & 7);literal.append(value)
    packet = bytes(mask + literal)
    # length120 is unambiguously raw. Denser rows are never truncated or
    # rejected merely for exceeding the current raster's61-byte prefetch.
    return packet if len(packet) < 120 else row


def decode(packet):
    packet = bytes(packet)
    if len(packet) == 120:return packet
    if not 15 <= len(packet) < 120:raise ValueError('paired packet length')
    if sum(value.bit_count() for value in packet[:15]) != len(packet) - 15:
        raise ValueError('paired bitmap length does not match literals')
    result = bytearray(120);cursor = 15
    for i in range(120):
        if packet[i >> 3] >> (i & 7) & 1:
            result[i] = packet[cursor];cursor += 1
    return bytes(result)


def semantic_row(raw, colors, blue, phase):
    """Blue is semantic ID0; distinct normal/tired identities stay distinct."""
    assert len(raw) == 448 and phase in (0, 1, 2)
    colors = [tuple(c) for c in colors];background = (blue, blue)
    assert len(colors) <= 16 and len(set(colors)) == len(colors) and background in colors
    ordered = [background, *(c for c in colors if c != background)]
    ids = {c: i for i, c in enumerate(ordered)}
    pixels = [background] * 8 + list(zip(raw[:224], raw[224:])) + [background] * 10
    indices = [ids[c] for c in pixels[phase:phase + 240]]
    return pairs(indices), ordered
