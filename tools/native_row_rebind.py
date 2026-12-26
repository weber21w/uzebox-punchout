"""Rebind every NR45 predictive SPI operand to an explicit TR47 record ID."""
import struct
from native_row_predict import decode, encode


def rebind(stream, ids):
    assert stream[:4] == b'NR45' and stream[19] == 1
    source = stream[20:]
    classes = struct.unpack_from('<H', stream, 6)[0]
    dictionary = struct.unpack_from('<H', stream, 14)[0]
    keys = stream[18]
    word = lambda at: struct.unpack_from('<H', source, at)[0]
    roots, vectors, exceptions = {}, set(), set()
    for root in range(classes+1):
        pointer = word(root*2)
        if pointer&32768:
            vectors.add(pointer&32767);roots[root] = pointer
        elif pointer:
            at = pointer+1;entries = []
            for _ in range(source[pointer]):
                start = at
                other = source[at];at += 1+2*(other == 255)
                flags = source[at];at += 1+bool(flags&1)+bool(flags&2)+bool(flags&4)
                prefix = source[start:at]
                vector = word(at);at += 2
                exception = word(at) if flags&8 else 0;at += 2*bool(flags&8)
                vectors.add(vector)
                if exception:exceptions.add(exception)
                entries.append((prefix, vector, exception, bool(flags&8)))
            roots[root] = entries
    prefix_end = dictionary+2*(keys+1)
    for index in range(1, keys+1):
        at = word(dictionary+2*index)
        prefix_end = max(prefix_end, at+1+source[at])
    logical = bytearray(source[:prefix_end])
    vector_map = {0: 0, 32767: 32767};exception_map = {0: 0}
    references = rows_checked = 0
    inverse = {value: key for key, value in ids.items()}
    def convert(raw, count):
        nonlocal references, rows_checked
        old = decode(raw, count);new = []
        for row in old:
            value = dict(row)
            if row['spi'] is not None:
                normal, tired, x, follows = row['spi']
                value['spi'] = ids[normal], ids[tired], x, follows
                references += 2
            new.append(value)
        coded = encode(new)
        assert decode(coded, count) == new
        # Invert the ID substitution and compare every calibrated operand,
        # including actor order, coordinates, KO, scroll and tired selection.
        restored = []
        for row in decode(coded, count):
            value = dict(row)
            if row['spi'] is not None:
                normal, tired, x, follows = row['spi']
                value['spi'] = inverse[normal], inverse[tired], x, follows
            restored.append(value)
        assert restored == old
        rows_checked += count
        assert len(coded) <= 255
        return coded
    dedup = {}
    for pointer in sorted(vectors-{0, 32767}):
        tag = source[pointer];mode, size = tag>>6, tag&63;at = pointer+1
        if size == 63:size = source[at];at += 1
        valid = 255;empty = 255 if mode == 1 else 0
        if mode == 2:empty = source[at];at += 1
        elif mode == 3:valid, empty = source[at:at+2];at += 2
        payload = convert(source[at:at+size], valid.bit_count())
        coded = bytes(((mode<<6)|min(63, len(payload)),))
        if len(payload) >= 63:coded += bytes((len(payload),))
        if mode == 2:coded += bytes((empty,))
        elif mode == 3:coded += bytes((valid, empty))
        coded += payload
        if coded not in dedup:dedup[coded] = len(logical);logical += coded
        vector_map[pointer] = dedup[coded]
    dedup = {}
    for pointer in sorted(exceptions):
        at = pointer+1;coded = bytearray((source[pointer],))
        for _ in range(source[pointer]):
            index, anchor, mask, size = source[at:at+4];at += 4
            payload = convert(source[at:at+size], mask.bit_count());at += size
            coded += bytes((index, anchor, mask, len(payload)))+payload
        coded = bytes(coded)
        if coded not in dedup:dedup[coded] = len(logical);logical += coded
        exception_map[pointer] = dedup[coded]
    for root, entries in roots.items():
        if isinstance(entries, int):pointer = 32768|vector_map[entries&32767]
        else:
            pointer = len(logical);logical.append(len(entries))
            for prefix, vector, exception, present in entries:
                logical += prefix+struct.pack('<H', vector_map[vector])
                if present:logical += struct.pack('<H', exception_map[exception])
        struct.pack_into('<H', logical, root*2, pointer)
    assert len(logical) < 32767
    header = bytearray(stream[:20]);header[:4] = b'NR52'
    struct.pack_into('<H', header, 8, len(logical))
    return bytes(header)+logical, dict(references=references, rows_checked=rows_checked,
        old_bytes=len(stream), bytes=20+len(logical))
