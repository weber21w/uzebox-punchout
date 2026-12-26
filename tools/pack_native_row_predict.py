#!/usr/bin/env python3
"""Repack verified NR43 operands with independent bounded row predictors."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from native_row_predict import legacy_program, encode, decode
from pose_codec import pack
from pack_native_row_dispatch import uncompress


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compact-masks', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/'validation.json').write_text('{"passed":false}\n')
    bindings = {}

    def read(path):
        raw = path.read_bytes()
        bindings[str(path.resolve())] = hashlib.sha256(raw).hexdigest()
        return raw

    previous = json.loads(read(args.source/'validation.json'))
    assert previous['passed']
    for path, digest in previous['source_bindings'].items():
        assert hashlib.sha256(read(Path(path))).hexdigest() == digest
    cases = []
    for old in previous['cases']:
        match = old['match']
        physical = read(args.source/f'lookup-{match:02}.bin')
        source = read(args.source/f'logical-{match:02}.bin')
        assert hashlib.sha256(physical).hexdigest() == old['sha256']
        assert hashlib.sha256(source).hexdigest() == old['logical_sha256']
        (magic, opponent, shift, classes, size, blocks, directory, dictionary,
         blank, keys, reserved) = struct.unpack_from('<4sBB6HBB', physical)
        assert magic == b'NR43' and size == len(source) and opponent == match and not reserved
        word = lambda at: struct.unpack_from('<H', source, at)[0]
        vectors, exceptions, roots = set(), set(), {}
        for root in range(classes + 1):
            pointer = word(root*2)
            if pointer & 32768:
                vectors.add(pointer & 32767)
                roots[root] = pointer
            elif pointer:
                at = pointer
                count = source[at]
                at += 1
                entries = []
                for _ in range(count):
                    start = at
                    other = source[at]
                    at += 1
                    if other == 255:
                        at += 2
                    flags = source[at]
                    at += 1 + bool(flags & 1) + bool(flags & 2) + bool(flags & 4)
                    prefix = source[start:at]
                    vp = word(at)
                    at += 2
                    ep = word(at) if flags & 8 else 0
                    at += 2 if flags & 8 else 0
                    vectors.add(vp)
                    if ep:
                        exceptions.add(ep)
                    entries.append((prefix, vp, ep, bool(flags & 8)))
                roots[root] = entries
        # Dictionary entries precede all row vectors and exception programs.
        prefix_end = dictionary + 2*(keys + 1)
        for index in range(1, keys + 1):
            at = word(dictionary + 2*index)
            prefix_end = max(prefix_end, at + 1 + source[at])
        logical = bytearray(source[:prefix_end])
        vector_map = {0:0, 32767:32767}
        exception_map = {0:0}
        vector_bytes_before = vector_bytes_after = checked = 0

        def payload(at, mask):
            nonlocal checked
            rows = []
            for fine in range(8):
                if mask >> fine & 1:
                    row, at = legacy_program(source, at)
                    rows.append(row)
            raw = encode(rows)
            assert decode(raw, len(rows)) == rows
            checked += len(rows)
            assert len(raw) + 2 < 256
            # The count lets an independent reader validate the entire payload
            # even if the requested fine row appears before its last program.
            return raw, at, len(rows)

        dedup = {}
        for pointer in sorted(vectors - {0,32767}):
            raw, end, count = payload(pointer + 2, source[pointer])
            if args.compact_masks:
                valid,empty=source[pointer:pointer+2]
                mode=0 if valid==255 and not empty else 1 if valid==255 and empty==255 else 2 if valid==255 else 3
                coded=bytes(((mode<<6)|min(63,len(raw)),))
                if len(raw)>=63:coded+=bytes((len(raw),))
                if mode==2:coded+=bytes((empty,))
                if mode==3:coded+=bytes((valid,empty))
                coded+=raw
            else:
                coded = source[pointer:pointer+2] + bytes((len(raw),count)) + raw
            if coded not in dedup:
                dedup[coded] = len(logical)
                logical += coded
            vector_map[pointer] = dedup[coded]
            vector_bytes_before += end - pointer
            vector_bytes_after += len(coded)
        dedup = {}
        exception_bytes_before = exception_bytes_after = 0
        for pointer in sorted(exceptions):
            at = pointer
            count = source[at]
            at += 1
            coded = bytearray((count,))
            for _ in range(count):
                index, anchor, mask, length = source[at:at+4]
                at += 4
                start = at
                raw, at, count = payload(at, mask)
                assert at == start + length
                if not args.compact_masks:raw=bytes((len(raw),count))+raw
                coded += bytes((index, anchor, mask, len(raw))) + raw
            if bytes(coded) not in dedup:
                dedup[bytes(coded)] = len(logical)
                logical += coded
            exception_map[pointer] = dedup[bytes(coded)]
            exception_bytes_before += at - pointer
            exception_bytes_after += len(coded)
        for root, entries in roots.items():
            if isinstance(entries, int):
                pointer = 32768 | vector_map[entries & 32767]
            else:
                pointer = len(logical)
                logical.append(len(entries))
                for prefix, vp, ep, has_exceptions in entries:
                    logical += prefix + struct.pack('<H', vector_map[vp])
                    if has_exceptions:
                        logical += struct.pack('<H', exception_map[ep])
            struct.pack_into('<H', logical, root*2, pointer)
        assert len(logical) < 32767
        chunks = [bytes(logical[at:at+(1<<shift)]) for at in range(0,len(logical),1<<shift)]
        physical = bytearray(20+2*len(chunks))
        for index, raw in enumerate(chunks):
            coded = pack(raw)
            offset = len(physical)
            if len(coded) >= len(raw):
                offset |= 32768
                physical += raw
            else:
                assert uncompress(coded,len(raw)) == raw
                physical += coded
            struct.pack_into('<H',physical,20+index*2,offset)
        assert len(physical) < 32768
        struct.pack_into('<4sBB6HBB',physical,0,b'NR44',match,shift,classes,len(logical),len(chunks),20,dictionary,blank,keys,int(args.compact_masks))
        (args.output/f'logical-{match:02}.bin').write_bytes(logical)
        (args.output/f'lookup-{match:02}.bin').write_bytes(physical)
        case = dict(match=match,logical_bytes=len(logical),packed_bytes=len(physical),
                    previous_packed_bytes=old['packed_bytes'],bytes_saved=old['packed_bytes']-len(physical),
                    free_before=old['free_before'],fits_total_free=len(physical)<=old['free_before'],
                    over_bytes=max(0,len(physical)-old['free_before']),
                    vector_bytes_before=vector_bytes_before,vector_bytes_after=vector_bytes_after,
                    exception_bytes_before=exception_bytes_before,exception_bytes_after=exception_bytes_after,
                    predictor_rows_roundtripped=checked,sha256=hashlib.sha256(physical).hexdigest(),
                    logical_sha256=hashlib.sha256(logical).hexdigest())
        cases.append(case)
        print('Predictive native lookup',match,old['packed_bytes'],'->',len(physical),'free',old['free_before'],flush=True)
    for name in (__file__,'native_row_predict.py'):
        path = Path(name)
        read(path if path.is_absolute() else Path(__file__).parent/path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    result = dict(passed=True,format='NR44',layout_version=int(args.compact_masks),component_only=True,runtime_integrated=False,
                  allocated=False,ship_eligible=False,lookup_decoder_verified=False,
                  chunk_shift=previous['chunk_shift'],existing_drawing_entries_and_pixel_records_only=True,
                  source_frame_context_ids_in_keys=False,cases=cases,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__ == '__main__':
    main()
