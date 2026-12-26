"""Enumerate the entire resident source graph, independently of captures.

The native frontend emits IDs from NR52 programs, FG64 vectors, or the
header's empty source. Legacy pose programs must be disabled. Walking every
root and vector retains even programs absent from all recorded gameplay.
"""
import struct
from native_row_predict import decode


def metadata_graph(stream, source=lambda rid: rid):
    assert stream[:4] == b'NR52' and stream[19] == 1
    raw = stream[20:]
    assert len(raw) == struct.unpack_from('<H', stream, 8)[0]
    classes = struct.unpack_from('<H', stream, 6)[0]
    assert (classes+1)*2 <= len(raw)
    ids = set()
    programs = []
    def take(at, size):
        assert 0 <= at <= len(raw) and size <= len(raw)-at
        return raw[at:at+size]
    def word(at):
        return int.from_bytes(take(at, 2), 'little')
    def payload(at, size, count):
        rows = decode(take(at, size), count)
        result = []
        for row in rows:
            spi = row['spi']
            if spi is not None:
                normal, tired, x, follows = spi
                ids.update((normal, tired))
                spi = (source(normal), source(tired), x, follows)
            result.append((row['ko'], tuple(row['draws']), spi))
        programs.append((at, size, count))
        return tuple(result)
    vector_cache = {}
    def vector(at):
        if at in (0, 32767):
            return ('special', at)
        if at in vector_cache:
            return vector_cache[at]
        start = at; tag = take(at, 1)[0]; at += 1
        mode, size = tag >> 6, tag & 63
        if size == 63:
            size = take(at, 1)[0]; at += 1
        valid, empty = 255, 255 if mode == 1 else 0
        if mode == 2:
            empty = take(at, 1)[0]; at += 1
        elif mode == 3:
            valid, empty = take(at, 2); at += 2
        value = (mode, valid, empty, payload(at, size, valid.bit_count()))
        # The start is not needed by canonical semantics; the payload list
        # is also retained for direct execution with the runtime decoder.
        vector_cache[start] = value
        return value
    exception_cache = {}
    def exception(at):
        if not at:
            return ()
        if at in exception_cache:
            return exception_cache[at]
        start = at; count = take(at, 1)[0]; at += 1; values = []
        for _ in range(count):
            index, anchor, mask, size = take(at, 4); at += 4
            values.append((index, anchor, mask, payload(at, size, mask.bit_count())))
            at += size
        exception_cache[start] = tuple(values)
        return tuple(values)
    roots = []
    for root in range(classes+1):
        pointer = word(root*2)
        if not pointer:
            roots.append(None)
        elif pointer & 32768:
            roots.append(('direct', vector(pointer & 32767)))
        else:
            count = take(pointer, 1)[0]; at = pointer+1; entries = []
            for _ in range(count):
                start = at; other = take(at, 1)[0]; at += 1
                if other == 255:
                    take(at, 2); at += 2
                flags = take(at, 1)[0]; at += 1
                at += bool(flags & 1)+bool(flags & 2)+bool(flags & 4)
                prefix = take(start, at-start)
                vp = word(at); at += 2; ep = 0
                if flags & 8:
                    ep = word(at); at += 2
                entries.append((prefix, vector(vp), exception(ep)))
            roots.append(('conditional', tuple(entries)))
    # Glyph dictionary bytes determine foreground matching. They must remain
    # exact independently of reordered program pointers and payload sizes.
    dictionary = struct.unpack_from('<H', stream, 14)[0]
    keys = stream[18]
    glyphs = tuple(take(word(dictionary+2*i), 1+take(word(dictionary+2*i), 1)[0])
                   for i in range(1, keys+1))
    header = bytearray(stream[:20]); header[8:10] = b'\0\0'
    return dict(ids=ids, roots=tuple(roots), glyphs=glyphs, header=bytes(header),
                widths=take((classes+1)*2,classes+1),
                programs=tuple(sorted(set(programs))))


def resident_graph(image, layout):
    assert image[32768:32772] == b'PN52'
    assert struct.unpack_from('<H', image, 32778)[0] == 0
    assert struct.unpack_from('<I', image, 32800)[0] == 0, 'Legacy pose source consumer enabled'
    stream = b''.join(image[p['address']:p['address']+p['bytes']]
                      for p in layout['native_row_lookup']['segments'])
    graph = metadata_graph(stream)
    fg = layout['foreground_index']; index = image[fg['address']:fg['address']+fg['bytes']]
    assert index[:4] == b'FG64' and len(index) == struct.unpack_from('<H', index, 16)[0]
    vectors = struct.unpack_from('<H', index, 14)[0]
    assert vectors <= len(index) and (len(index)-vectors) % 25 == 0
    foreground = {struct.unpack_from('<H', index, at+1+y*3)[0]
                  for at in range(vectors, len(index), 25) for y in range(8) if index[at] >> y & 1}
    zero = struct.unpack_from('<I', image, 32792)[0]
    count = layout['packed_records']['records']
    ids = graph['ids'] | foreground | {zero}
    assert ids and all(0 <= rid < count for rid in ids)
    # No prepopulated cache may contain a source ID outside these roots.
    pair = layout['native_source_pair']
    for address in pair['tags']:
        assert image[address:address+pair['slots']*2] == bytes([255])*pair['slots']*2
    for offset in (28, 74, 86):
        assert image[layout['fixed_addresses']['extra']+offset] == 0
    return dict(ids=ids, metadata=graph, stream=stream, index=index,
                foreground_ids=foreground, zero=zero, vector_start=vectors)


def pixels(record, palette, blue):
    assert len(record) == 22
    return bytes(palette[ch*256+code] for code in record[:21] for ch in range(3))+bytes((record[21]^blue,))
