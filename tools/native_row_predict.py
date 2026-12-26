"""Predict adjacent row operands without changing drawing code or pixel records.

Each vector/exception payload resets its predictors. Operands are bounded to
the original AVR/128K address widths. This is a lossless metadata codec, not a
new drawing mode or an implemented AVR frontend.
"""


class BitsOut:
    def __init__(self):
        self.value = 0
        self.count = 0

    def put(self, value, width):
        assert 0 <= value < 1 << width
        self.value |= value << self.count
        self.count += width

    def finish(self):
        return self.value.to_bytes((self.count + 7) // 8, 'little')


class BitsIn:
    def __init__(self, raw):
        self.raw = bytes(raw)
        self.at = 0

    def get(self, width):
        if self.at + width > len(self.raw) * 8:
            raise ValueError('Truncated predictive row operand')
        value = 0
        for bit in range(width):
            value |= (self.raw[(self.at + bit) // 8] >> ((self.at + bit) & 7) & 1) << bit
        self.at += width
        return value

    def finish(self):
        remaining = len(self.raw) * 8 - self.at
        if remaining > 7 or self.get(remaining):
            raise ValueError('Trailing predictive row payload')


def legacy_program(raw, at):
    """Read one NR43 byte program, retaining all calibrated operand fields."""
    def get(width):
        nonlocal at
        if at + width > len(raw):
            raise ValueError('Truncated NR43 row program')
        result = int.from_bytes(raw[at:at + width], 'little')
        at += width
        return result

    value = get(2)
    ko = value == 1
    if ko:
        value = get(2)
    spi = None
    draws = []
    if value & 32768:
        flags, x = get(1), get(1)
        assert not flags & 132
        normal = (value & 32767) | (flags & 3) << 15
        tired = get(3) if flags & 8 else normal
        spi = normal, tired, x, bool(flags & 64)
        for mask in (16, 32):
            if flags & mask:
                draws.append((get(2), get(1)))
    elif value:
        draws.append((value & 16383, get(1)))
        if value & 16384:
            draws.append((get(2), get(1)))
    return dict(ko=ko, draws=draws, spi=spi), at


def encode(rows):
    out = BitsOut()
    previous_pc = [0, 0]
    previous_x = [0, 0, 0]
    previous_spi = 0

    def x(value, slot):
        delta = (value - previous_x[slot] + 128) % 256 - 128
        if delta in (-1, 0, 1):
            out.put(delta + 1, 2)
        else:
            out.put(3, 2)
            out.put(value, 8)
        previous_x[slot] = value

    for row in rows:
        spi, draws, ko = row['spi'], row['draws'], row['ko']
        # Prefixes are emitted in their reading order (least significant bit
        # first in storage): A=0, SPI=10, blank=110, mixed/dual/KO=111xx.
        if spi is None and len(draws) == 1 and not ko:
            out.put(0, 1)
        elif spi is not None and not draws and not ko:
            out.put(1, 2)
        elif spi is None and not draws and not ko:
            out.put(3, 3)
        else:
            out.put(7, 3)
            if ko:
                assert spi is not None and len(draws) in (1, 2)
                out.put(3, 2)
                out.put(len(draws) - 1, 1)
            else:
                assert (spi is not None and len(draws) in (1, 2)) or (spi is None and len(draws) == 2)
                out.put(len(draws) - 1 if spi is not None else 2, 2)
        if spi is not None:
            normal, tired, sx, follows = spi
            delta = normal - previous_spi
            small = 0 <= delta < 128
            out.put(not small, 1)
            out.put(delta if small else normal, 7 if small else 17)
            previous_spi = normal
            x(sx, 2)
            out.put(follows, 1)
            out.put(tired != normal, 1)
            if tired != normal:
                out.put(tired, 17)
        for slot, (pc, dx) in enumerate(draws):
            delta = pc - previous_pc[slot]
            small = 0 <= delta < 32
            out.put(not small, 1)
            out.put(delta if small else pc, 5 if small else 14 + slot)
            previous_pc[slot] = pc
            x(dx, slot)
    return out.finish()


def decode(raw, count):
    if not 0 <= count <= 8:
        raise ValueError('Invalid predictive row count')
    bits = BitsIn(raw)
    previous_pc = [0, 0]
    previous_x = [0, 0, 0]
    previous_spi = 0
    result = []

    def x(slot):
        code = bits.get(2)
        value = bits.get(8) if code == 3 else (previous_x[slot] + code - 1) & 255
        previous_x[slot] = value
        return value

    for _ in range(count):
        ko = False
        if not bits.get(1):
            has_spi, n = False, 1
        elif not bits.get(1):
            has_spi, n = True, 0
        elif not bits.get(1):
            has_spi, n = False, 0
        else:
            mode = bits.get(2)
            has_spi = mode != 2
            if mode == 3:
                ko, n = True, bits.get(1) + 1
            else:
                n = mode + 1 if has_spi else 2
        spi = None
        if has_spi:
            absolute = bits.get(1)
            normal = bits.get(17) if absolute else previous_spi + bits.get(7)
            if normal >= 131072:
                raise ValueError('SPI predictor overflow')
            previous_spi = normal
            sx = x(2)
            follows, alternate = bool(bits.get(1)), bits.get(1)
            tired = bits.get(17) if alternate else normal
            spi = normal, tired, sx, follows
        draws = []
        for slot in range(n):
            absolute = bits.get(1)
            pc = bits.get(14 + slot) if absolute else previous_pc[slot] + bits.get(5)
            if not 0 < pc < 1 << (14 + slot):
                raise ValueError('Drawing predictor overflow')
            previous_pc[slot] = pc
            draws.append((pc, x(slot)))
        result.append(dict(ko=ko, draws=draws, spi=spi))
    bits.finish()
    return result
