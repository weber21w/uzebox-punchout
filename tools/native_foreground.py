"""Exact normalized foreground keys and source-pixel interpretation."""


def normalize(raw):
    assert len(raw)%5 == 0
    if not raw:
        return 0, 0, b''
    left = min(raw[4::5])
    right = max(raw[4::5])
    shift = (-raw[2] if raw[3]&128 else raw[2])&7
    result = bytearray((len(raw)//5, max(0, 16-left), max(0, right-232)))
    for at in range(0, len(raw), 5):
        bank, tile, phase, attr, x = raw[at:at+5]
        phase = (phase+(shift if attr&128 else -shift))&7
        result += bytes((bank, tile, (phase<<2)|(attr&0xc3), x-left))
    return left, shift, bytes(result)


def render(chr_rom, key, fine, palette, blue):
    assert len(palette) == 16 and 0 <= fine < 8
    if not key:
        return bytes((blue,))*256
    count, clip_left, clip_right = key[:3]
    assert len(key) == 3+count*4 and 1 <= count <= 61 and clip_left <= 7 and clip_right <= 7
    right = max(key[6::4])+8-clip_right
    pixels = bytearray((blue,))*256
    owned = set()
    for at in range(3, len(key), 4):
        bank, tile, flags, x = key[at:at+4]
        phase = flags>>2&7
        row = (phase+(-fine if flags&128 else fine))&7
        address = bank*4096+tile*16+row
        lo, hi = chr_rom[address], chr_rom[address+8]
        for dx in range(8):
            column = x+dx
            bit = dx if flags&64 else 7-dx
            value = (lo>>bit&1)|((hi>>bit&1)<<1)
            if not clip_left <= column < right or not value or column in owned:
                continue
            owned.add(column)
            pixels[column] = palette[(flags&3)*4+value]
    return bytes(pixels)


def strip(pixels, blue):
    first = next((i for i, v in enumerate(pixels) if v != blue), 0)
    end = next((i+1 for i in range(len(pixels)-1, -1, -1) if pixels[i] != blue), first)
    return first, pixels[first:end]
