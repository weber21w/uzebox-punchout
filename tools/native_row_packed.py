"""Strict reader for NR43 row metadata, with one caller-sized block cache.

This is an independent host decoder, not an AVR integration. All lookups use
glyph IDs, positions and exact sprite keys; no recorded frame IDs are accepted.
"""
import struct


class UnknownRow(ValueError):
    pass


class PackedRows:
    def __init__(self, data):
        self.data = bytes(data)
        if len(data) < 20:
            raise ValueError('Truncated row header')
        (magic, self.match, self.shift, self.classes, self.size, self.blocks,
         directory, self.dictionary, self.blank, self.key_count, reserved) = struct.unpack_from('<4sBB6HBB', data)
        if (magic != b'NR43' or not 6 <= self.shift <= 10 or not self.classes <= 512
                or reserved or directory != 20 or self.blocks != (self.size + (1 << self.shift) - 1) >> self.shift
                or len(data) < directory + 2 * self.blocks):
            raise ValueError('Invalid row header')
        self.offsets = struct.unpack_from('<' + 'H' * self.blocks, data, directory)
        first = directory + 2 * self.blocks
        offsets = [v & 32767 for v in self.offsets]
        if not offsets or offsets[0] != first or any(a >= b for a, b in zip(offsets, offsets[1:])) or offsets[-1] >= len(data):
            raise ValueError('Invalid block directory')
        self.cache_index = None
        self.cache = b''
        self.block_loads = self.physical_reads = 0

    def byte(self, address):
        if not 0 <= address < self.size:
            raise ValueError('Logical address outside metadata')
        index = address >> self.shift
        if index != self.cache_index:
            start = self.offsets[index] & 32767
            end = (self.offsets[index + 1] & 32767) if index + 1 < self.blocks else len(self.data)
            raw = self.data[start:end]
            size = min(1 << self.shift, self.size - (index << self.shift))
            if self.offsets[index] & 32768:
                if len(raw) != size:
                    raise ValueError('Invalid literal block length')
                decoded = raw
            else:
                decoded = bytearray()
                at = 0
                while at < len(raw) and len(decoded) < size:
                    token = raw[at]
                    at += 1
                    if token < 128:
                        if not token or at + token > len(raw) or len(decoded) + token > size:
                            raise ValueError('Invalid literal run')
                        decoded.extend(raw[at:at + token])
                        at += token
                    else:
                        count = token - 125
                        if at == len(raw) or not 0 < raw[at] <= len(decoded) or len(decoded) + count > size:
                            raise ValueError('Invalid back reference')
                        distance = raw[at]
                        at += 1
                        for _ in range(count):
                            decoded.append(decoded[-distance])
                if at != len(raw) or len(decoded) != size:
                    raise ValueError('Invalid coded block length')
            self.cache = bytes(decoded)
            self.cache_index = index
            self.block_loads += 1
            self.physical_reads += len(raw)
        return self.cache[address & ((1 << self.shift) - 1)]

    def word(self, at):
        return self.byte(at) | self.byte(at + 1) << 8

    def program(self, at, anchor, scroll):
        word = self.word(at)
        at += 2
        ko = word == 1
        if ko:
            word = self.word(at)
            at += 2
        delta = 176 - scroll
        result = dict(ko=ko, draws=[], spi=None)

        def draw(pointer):
            nonlocal at
            x = ((anchor * 8 + self.byte(at)) & 255) + delta
            at += 1
            result['draws'].append((pointer, x))

        if word & 32768:
            flags = self.byte(at)
            relative = self.byte(at + 1)
            at += 2
            if flags & 132:
                raise ValueError('Invalid SPI flags')
            normal = (word & 32767) | (flags & 3) << 15
            tired = normal
            if flags & 8:
                tired = self.byte(at) | self.byte(at + 1) << 8 | self.byte(at + 2) << 16
                at += 3
                if tired >= 131072:
                    raise ValueError('Invalid tired pixel address')
            x = ((anchor * 8 + relative) & 255) + (delta if flags & 64 else 0)
            result['spi'] = (normal, tired, x)
            if flags & 16:
                pointer = self.word(at)
                at += 2
                draw(pointer)
            if flags & 32:
                if not flags & 16:
                    raise ValueError('Second drawing without first drawing')
                pointer = self.word(at)
                at += 2
                draw(pointer)
        elif word:
            draw(word & 16383)
            if word & 16384:
                pointer = self.word(at)
                at += 2
                draw(pointer)
        return result, at

    def vector_info(self, at):
        return self.byte(at),self.byte(at+1),at+2,None

    def selected_program(self, at, mask, fine, anchor, scroll, size=None):
        end=at+size if size is not None else None
        for row in range(fine+1):
            if mask>>row&1:
                result,at=self.program(at,anchor,scroll)
        if end is not None and at>end:
            raise ValueError('Exception program exceeds payload')
        return result

    def lookup(self, key, foreground=b'', scroll=176):
        if len(key) != 7 or not 0 <= scroll <= 255:
            raise UnknownRow('Invalid row input')
        mac, ref, fine, mo, ro = struct.unpack('<HHBBB', key)
        if mac > self.classes or ref > self.classes or fine > 7:
            raise UnknownRow('Invalid glyph ID or fine row')
        width_at = 2 * (self.classes + 1)
        mw, rw = self.byte(width_at + mac), self.byte(width_at + ref)
        if ((mac and (not mw & 64 or not 9 <= mo <= 16)) or (not mac and mo)
                or (ref and (not rw & 128 or not (ro <= 7 or 16 <= ro <= 32))) or (not ref and ro)):
            raise UnknownRow('Invalid glyph role or origin')
        if foreground:
            if (not 7 <= len(foreground) <= 307 or (len(foreground) - 2) % 5
                    or foreground[:2] != bytes((self.match, scroll))):
                raise UnknownRow('Invalid foreground key')
            for at in range(2, len(foreground), 5):
                bank, tile, phase, attr, x = foreground[at:at + 5]
                if bank > 31 or phase > 7 or attr & 28 or not 8 < x < 240:
                    raise UnknownRow('Invalid foreground sprite')
        anchor = mo if mac else ro
        relative = ro - mo if mac and ref else 0
        extent = max(mw & 63 if mac else 0, relative + (rw & 63) if ref else 0)
        right = (28 - anchor) * 8
        clip = right & 255 if right < extent * 8 else 255
        root = mac or ref
        pointer = self.word(root * 2)
        vector = exceptions = 0
        if pointer & 32768:
            if (mac and ref) or clip != 255:
                raise UnknownRow('Direct root requires an unclipped solo glyph')
            vector = pointer & 32767
        elif pointer:
            at = pointer
            count = self.byte(at)
            at += 1
            found = False
            for _ in range(count):
                other = self.byte(at)
                at += 1
                if other == 255:
                    other = self.word(at)
                    at += 2
                flags = self.byte(at)
                at += 1
                if flags & 240:
                    raise ValueError('Invalid case flags')
                rel = self.byte(at) if flags & 1 else 0
                at += bool(flags & 1)
                edge = self.byte(at) if flags & 2 else 255
                at += bool(flags & 2)
                origin = self.byte(at) if flags & 4 else 255
                at += bool(flags & 4)
                vp = self.word(at)
                at += 2
                ep = self.word(at) if flags & 8 else 0
                at += 2 if flags & 8 else 0
                if other == (ref if mac else 0) and rel == relative & 255 and edge == clip and origin in (255, anchor):
                    if found:
                        raise ValueError('Ambiguous row case')
                    vector, exceptions, found = vp, ep, True
        if foreground and foreground[0] != self.match:
            raise UnknownRow('Wrong opponent foreground key')
        if exceptions and foreground:
            stripped = foreground[1:]
            fg_id = 0
            for index in range(1, self.key_count + 1):
                at = self.word(self.dictionary + index * 2)
                length = self.byte(at)
                if length == len(stripped) and all(self.byte(at + 1 + n) == v for n, v in enumerate(stripped)):
                    fg_id = index
                    break
            at = exceptions
            count = self.byte(at)
            at += 1
            for _ in range(count):
                index, origin, mask, size = (self.byte(at + n) for n in range(4))
                at += 4
                end = at + size
                if index == fg_id and origin == anchor and mask >> fine & 1:
                    return self.selected_program(at,mask,fine,anchor,scroll,size)
                at = end
        if not vector:
            raise UnknownRow('Unknown glyph combination')
        if vector == 32767:
            return dict(ko=False, draws=[], spi=None)
        valid,empty,at,size=self.vector_info(vector)
        if not valid >> fine & 1 or (foreground and empty >> fine & 1):
            raise UnknownRow('Unknown foreground or fine row')
        return self.selected_program(at,valid,fine,anchor,scroll,size)
