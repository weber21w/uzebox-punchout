#!/usr/bin/env python3
"""Bind real partial-update query traces and explicitly ideal cache bounds."""
from collections import Counter, OrderedDict
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]


def decode(state, key, raw):
    assert len(state) == 20 and len(raw) == 25 and len(key) == 5 + key[2] * 4
    rows, zero = struct.unpack_from('<H', state, 12)[0], struct.unpack_from('<H', state, 16)[0]
    answer, mask = bytearray(), 0
    for fine in range(8):
        canonical = (fine + key[1]) & 7
        record, dx = struct.unpack_from('<Hb', raw, 1 + 3 * canonical)
        x = 88 if record == zero else key[0] + 8 + dx
        valid = bool(raw[0] & (1 << canonical)) and record < rows and 16 <= x < 144
        if valid:mask |= 1 << fine
        answer += struct.pack('<HB', record if valid else 65535, x if valid else 0)
    return mask, bytes(answer)


def cache_model(fields, canonical, slots, direct):
    counts = Counter()
    original_cost = model_cost = 0
    for field in fields:
        cache = {} if direct else OrderedDict()
        for row in field['reuse']:
            for q in row['foreground_queries']:
                key = bytes.fromhex(q['key'])[2:] if canonical else bytes.fromhex(q['key'])
                identity = q['index_namespace'], q['generation'], key
                original_cost += q['clocks'];counts['queries'] += 1
                if len(key) > 32:
                    counts['oversize_fallback'] += 1;model_cost += q['clocks'];continue
                h = 0xa7
                for b in key:h = (((h << 1) | (h >> 7)) & 255) ^ b
                slot = h & (slots - 1)
                hit = cache.get(slot) == identity if direct else identity in cache
                if hit:
                    counts['hits'] += 1
                    # One64-byte slot read +4command/address bytes. The raw
                    # payload model then executes the unchanged decoder.
                    model_cost += 68 * 16 + (q['decode_clocks'] if canonical else 0)
                    if not direct:cache.move_to_end(identity)
                else:
                    counts['misses'] += 1
                    # Optimistic read miss plus invalidation/data/ready
                    # writes, with3 write headers. No hash/guard CPU charge.
                    model_cost += q['clocks'] + 68 * 16 + (64 + 2 + 3 * 4) * 16
                    if direct:cache[slot] = identity
                    else:
                        cache[identity] = True
                        if len(cache) > slots:cache.popitem(last=False)
    return dict(canonical_payload=canonical, slots=slots, record_bytes=64, slot_storage_bytes=slots * 64,
                policy='direct rotate-XOR' if direct else 'ideal host LRU', counts=dict(counts),
                measured_original_query_clocks=original_cost, wire_only_model_query_clocks=model_cost,
                wire_only_model_clocks_saved=original_cost - model_cost,
                hash_compare_guard_namespace_CPU_omitted=True, actually_implemented=False)


def main():
    output = ROOT / 'build/native-fg-query-verification-v131.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for path, digest in value['source_bindings'].items():
            if path in bindings:assert bindings[path] == digest, path
            else:bind(path, digest)
        return value

    previous = report(ROOT / 'build/native-event-groups-verification-v130.json')
    assert not previous['ship_eligible'] and not previous['goal_complete']
    comparisons, digests = [], []
    field_key = lambda f: tuple(f[k] for k in ('family', 'match', 'snapshot_file', 'snapshot', 'tired', 'buffer', 'wide'))
    for cc in ('avr', 'gcc16'):
        trace = report(ROOT / f'build/native-fg-query-trace-{cc}-v131/validation.json')
        old = report(ROOT / f'build/native-event-groups-live-{cc}-v130/validation.json')
        assert trace['AVR_code_unchanged'] and trace['actual_foreground_query_keys_payloads_and_clocks_observed']
        assert not trace['cache_implemented'] and not trace['new_original_ROM_execution']
        assert trace['foreground_and_semantic_rows_equal_verified_original_C'] and trace['all_SPI_commands_exact']
        assert len(trace['fields']) == 5
        baseline = {field_key(f): f for f in old['fields']}
        digest, canonical_payloads = hashlib.sha256(), {}
        preparations = queries = 0
        sandman = []
        for field in trace['fields']:
            prior = baseline[field_key(field)]
            assert all(field[k] == prior[k] for k in ('semantic_sha256', 'command_sha256', 'prepare_clocks', 'payload_reads', 'payload_writes'))
            updates = {r['label']: r for r in prior['reuse']}
            for row in field['reuse']:
                preparations += 1
                assert all(row[k] == updates[row['label']][k] for k in ('mode', 'dirty_rows', 'prepare_clocks', 'command_sha256', 'payload_reads', 'payload_writes'))
                total = decode_cost = 0
                for q in row['foreground_queries']:
                    key, raw, state = bytes.fromhex(q['key']), bytes.fromhex(q['raw_vector']), bytes.fromhex(q['index_namespace'])
                    mask, result = decode(state, key, raw)
                    assert mask == q['return_mask'] and result.hex() == q['result'] and not q['index_error']
                    assert q['clocks'] > q['decode_clocks'] > 0 and not q['payload_writes']
                    assert q['generation'] == '0700' and state[19] == field['match']
                    identity = q['index_namespace'], q['generation'], key[2:]
                    assert canonical_payloads.get(identity, raw) == raw
                    canonical_payloads[identity] = raw
                    digest.update(repr((field_key(field), row['label'], q['index_namespace'], q['generation'], key, raw, mask, result)).encode())
                    total += q['clocks'];decode_cost += q['decode_clocks'];queries += 1
                assert total < row['prepare_clocks']
                if row['mode'] == 2:assert not row['foreground_queries']
                if field['match'] == 11 and row['dirty_rows'] == 32:
                    ideal = row['prepare_clocks'] - total
                    assert ideal > 124439
                    sandman.append(dict(label=row['label'], prepare_clocks=row['prepare_clocks'],
                                        actual_queries=len(row['foreground_queries']), query_clocks=total,
                                        decode_clocks=decode_cost, zero_cost_lookup_residual=ideal,
                                        zero_cost_lookup_remaining_gap=ideal - 124439,
                                        zero_cost_payload_cache_with_original_decoder_residual=ideal + decode_cost))
        assert preparations == 37 and queries == 280 and len(sandman) == 3
        models = [cache_model(trace['fields'], canonical, slots, direct)
                  for canonical in (False, True) for slots in (4, 16, 32) for direct in (False, True)]
        comparisons.append(dict(compiler=cc, base_fields=5, preparations=preparations, observed_queries=queries,
                                independent_decoded_vectors=queries, canonical_keys=len(canonical_payloads),
                                Sandman32=sandman, hypothetical_cache_models=models))
        digests.append(digest.hexdigest())
    assert len(set(digests)) == 1
    for path in (Path(__file__), ROOT / 'tools/trace_native_fg_queries_v131.py', ROOT / 'docs/native_fg_queries_v131.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, previous_goal_turn='progress', audit_only=True, component_only=True,
                 goal_complete=False, ship_eligible=False, new_release=False, cache_implemented=False,
                 actual_AVR_and_kernel_SPI_traces=True, AVR_code_unchanged=True,
                 exact_current_producer_fields_and_commands=True, original_trace_vectors_independently_decoded=True,
                 hypothetical_cache_CPU_and_allocation_not_verified=True,
                 zero_cost_lookup_only_cache_does_not_close_sampled_Sandman_gap=True,
                 comparison=comparisons, semantic_sha256=digests[0], release_sha256=release, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS actual FG query trace:', len(bindings), 'bindings;280 queries/compiler; no cache implemented;',
          'full goal INCOMPLETE', flush=True)


if __name__ == '__main__':
    main()
