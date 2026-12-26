#!/usr/bin/env python3
"""Exercise complete ROM knockdowns, rising poses and return to live fighting.

Only the starting health is changed, identically in both machines. An idle ROM
run determines a fixed controller stream; that saved stream is then replayed
without state repair. One-poll taps are an intentional negative control: the
original requires two identical nonzero polls and a released latch.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
from concurrent.futures import ProcessPoolExecutor, as_completed

import fuzz_fight_states as f
from fuzz_mac_motion import configure_fields, init_worker


def digest(data):
    return hashlib.sha256(data).hexdigest()


def make_stream(match, entry, mode, seed, limit):
    n = f.NesFight(match, entry)
    rng = random.Random(seed)
    down = resumed = None
    poses = set()
    buttons = bytearray()
    pending = bytearray()
    events = []
    delay = rng.randrange(0, 33)
    for tick in range(limit):
        if down is not None and tick >= down + delay:
            if not pending:
                if mode == 'one-poll':
                    hold, release = 1, 2
                elif mode == 'two-poll':
                    hold, release = 2, 2
                else:
                    hold, release = rng.randrange(1, 7), rng.randrange(1, 7)
                pending.extend(bytes((rng.choice((64, 128, 192)),)) * hold)
                pending.extend(bytes(release))
            button = pending.pop(0)
        else:
            button = 0
        buttons.append(button)
        row = n.frame(button)
        poses.add(row[0x61])
        if row[5] == 2 and down is None:
            down = tick
            events.append(dict(event='knockdown', update=tick + 1))
        if down is not None and resumed is None and row[0x391] and not row[5]:
            resumed = tick
            events.append(dict(event='live_gameplay', update=tick + 1))
        if row[0] in (0x40, 0xFD, 0xFE):
            events.append(dict(event='handoff', update=tick + 1, engine_state=row[0]))
            break
        if resumed is not None and tick >= resumed + 48:
            break
    return bytes(buttons), dict(events=events, poses=sorted(poses),
        knockdown_observed=down is not None, gameplay_resumed=resumed is not None,
        input_delay=delay, updates=len(buttons))


def run_getup_case(match, mode, seed, limit):
    entry = f.entry_for(match, 'one-health')
    buttons, reference = make_stream(match, entry, mode, seed, limit)
    result = f.run_case(match, 'one-health', mode, False, seed, len(buttons),
                        entry, buttons, 'getup-')
    result['getup_reference'] = reference
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--matches', nargs='+', type=int, default=list(range(14)))
    p.add_argument('--modes', nargs='+', choices=('one-poll', 'two-poll', 'fuzzy'),
                   default=['one-poll', 'two-poll', 'fuzzy'])
    p.add_argument('--seed', type=lambda s: int(s, 0), default=0x83193000)
    p.add_argument('--limit', type=int, default=4096)
    p.add_argument('--no-build', action='store_true')
    p.add_argument('--workers', type=int, default=1)
    a = p.parse_args()
    f.O = a.output.resolve()
    flags = ['-DPO_ROM_MAC_MOTION=1', '-DPO_ROM_OPP_PATTERN=1', '-DPO_MAC_SEQUENCE_TRACE=0']
    if not a.no_build:
        f.build(flags)
    built = json.loads((f.O / 'build-state.json').read_text())
    assert built['source_sha256'] == f.source_digest()
    assert built['extra_cflags'] == flags
    assert built['tool_sha256'] == digest(Path(f.__file__).read_bytes())
    f.validate_reference()
    configure_fields(True, flags)
    assert 1 <= a.workers <= 8
    cases = []
    tasks = []
    for match in a.matches:
        for mode_index, mode in enumerate(a.modes):
            seed = a.seed + match * 16 + mode_index
            tasks.append((match, mode, seed, a.limit))
    def record(result):
            cases.append(result)
            cases.sort(key=lambda c: (c['match'], c['seed']))
            print(result['match'], result['profile'], result['getup_reference'], result['first_difference'], flush=True)
            passed = all(c['first_difference'] is None and c['reference_unavailable'] is None
                and (c['matching_updates'] == c['requested_updates'] or c['reference_handoff'])
                for c in cases)
            report = dict(passed=passed, runtime_integrated=False,
                reference_scope='Original NMI, until first foreground engine handoff',
                build=built, tool_sha256=digest(Path(__file__).read_bytes()), cases=cases,
                matching_updates=sum(c['matching_updates'] for c in cases),
                resumed_cases=sum(c['getup_reference']['gameplay_resumed'] for c in cases))
            (f.O / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
            return report
    if a.workers == 1:
        for task in tasks:
            report = record(run_getup_case(*task))
    else:
        with ProcessPoolExecutor(max_workers=a.workers, initializer=init_worker,
                initargs=(str(f.O), f.PRIMARY, f.WATCH)) as pool:
            futures = [pool.submit(run_getup_case, *task) for task in tasks]
            for future in as_completed(futures):
                report = record(future.result())
    assert report['passed'], 'A saved get-up replay diverged'
    assert any(c['getup_reference']['gameplay_resumed'] for c in cases), 'No live recovery exercised'
    print('PASS', len(cases), 'cases;', report['matching_updates'], 'matching updates;',
          report['resumed_cases'], 'returned to live gameplay')


if __name__ == '__main__':
    main()
