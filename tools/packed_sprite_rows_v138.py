"""Experimental transport and offline producer; no runtime integration."""


def pack_pixels(x, tokens):
    assert 0 <= x <= 255 and len(tokens) == 8 and all(0 <= v < 16 for v in tokens)
    return bytes((x, *(tokens[i] | tokens[i + 1] << 4 for i in range(0, 8, 2))))


def plane_tokens(lo, hi, palette, flip=False):
    bits = range(8) if flip else range(7, -1, -1)
    values = [(lo >> bit & 1) | (hi >> bit & 1) << 1 for bit in bits]
    return [4 * palette + v if v else 0 for v in values]


def sprites(chr_rom, oam, y, height, state, low_fe, high_fe, background, mask):
    """Independently resolve eight hardware fetches then pack winning pixels.

    The caller supplies the incoming latches and exact background opacity.
    This is an offline prototype, not an AVR producer or frame preparation.
    Preserve claims even when a winning sprite is behind opaque background.
    """
    assert len(oam) == 256 and len(background) == 256 and height in (8, 16)
    low, high = state & 1, state >> 1 & 1
    claimed = bytearray(256);records = [];selected = []
    if y:
        for i in range(64):
            top = oam[4 * i] + 1
            if top <= y < top + height:
                selected.append(i)
                if len(selected) == 8:break
    for i in selected:
        sy, tile, attr, x = oam[4 * i:4 * i + 4]
        row = y - sy - 1
        if attr & 128:row = height - 1 - row
        table = tile & 1 if height == 16 else 0
        number = (tile & 254) + row // 8 if height == 16 else tile
        bank = (high_fe if high else 0) if table else (low_fe if low else 5)
        address = bank * 4096 + number * 16 + row % 8
        tokens = plane_tokens(chr_rom[address], chr_rom[address + 8], attr & 3, bool(attr & 64))
        trigger = table * 4096 + number * 16 + row % 8 + 8
        if trigger == 0xfd8:low = 0
        elif trigger == 0xfe8:low = 1
        elif 0x1fd8 <= trigger <= 0x1fdf:high = 0
        elif 0x1fe8 <= trigger <= 0x1fef:high = 1
        for dx, token in enumerate(tokens):
            at = x + dx
            if at >= 256 or not token or claimed[at]:
                tokens[dx] = 0
                continue
            claimed[at] = 1
            if not mask & 16 or attr & 32 and mask & 8 and background[at] & 3:
                tokens[dx] = 0
        records.append(pack_pixels(x, tokens))
    if y and height == 16 and len(selected) < 8:high = 1
    return b''.join(records), low | high << 1, tuple(selected)
