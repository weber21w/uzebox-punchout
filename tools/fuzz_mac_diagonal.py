#!/usr/bin/env python3
"""Compare staggered directional inputs with executed ROM fight updates.

Inputs include simultaneous diagonal presses, either component arriving up to
three polls early, deep holds, component releases, reversals, and exhausted Mac.
Each bout starts independently; no state is resynchronized during the replay.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import random
import shutil

import fuzz_fight_states as f
from fuzz_mac_motion import configure_fields, init_worker


def stream(seed):
    rng = random.Random(seed)
    out = bytearray()
    cases = []

    def add(button, count):
        out.extend(bytes((button,)) * count)

    for vertical in (4, 8):
        for horizontal in (1, 2):
            for lag in range(-3, 4):
                add(0, 16)
                start = len(out)
                if lag:
                    add(vertical if lag > 0 else horizontal, abs(lag))
                hold = rng.choice((1, 2, 3, 8, 14, 20, 40))
                add(vertical | horizontal, hold)
                # Release one component, re-add it while the other is held,
                # then reverse without requiring a neutral poll.
                add(rng.choice((vertical, horizontal)), 2)
                add(vertical | horizontal, 3)
                add(vertical | (horizontal ^ 3), 3)
                add(0, 24)
                cases.append(dict(vertical=vertical,horizontal=horizontal,
                                  lag_polls=lag,hold_polls=hold,start=start,end=len(out)))
    return bytes(out), cases


def chunks(buttons, coverage, maximum=384):
    """Restart between cases so a ROM bout ending cannot hide later inputs."""
    result = []
    start = 0
    first_block = 0
    for index, block in enumerate(coverage):
        if block['end'] - start > maximum:
            end = coverage[index - 1]['end']
            result.append(dict(start=start,end=end,first_block=first_block,last_block=index - 1))
            start, first_block = end, index
        assert block['end'] - start <= maximum
    result.append(dict(start=start,end=len(buttons),first_block=first_block,last_block=len(coverage) - 1))
    assert b''.join(buttons[c['start']:c['end']] for c in result) == buttons
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True, help='Existing bound native full-ROM host build')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--matches', type=int, nargs='+', default=list(range(14)))
    parser.add_argument('--scenarios', nargs='+', choices=('fresh','exhausted'), default=['fresh','exhausted'])
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--seed', type=lambda x:int(x,0), default=0x4694310)
    args = parser.parse_args()
    assert 1 <= args.workers <= 8 and set(args.matches) <= set(range(14))
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path):
        raw = path.read_bytes()
        bindings[str(path.resolve())] = hashlib.sha256(raw).hexdigest()
        return raw

    built = json.loads(bind(args.build/'build-state.json'))
    assert built['source_sha256'] == f.source_digest()
    assert '-DPO_ROM_MAC_MOTION=1' in built['extra_cflags']
    assert built['rom_sha256'] == hashlib.sha256(bind(f.R/'assets/punchout.nes')).hexdigest()
    assert built['tool_sha256'] == hashlib.sha256(bind(Path(f.__file__))).hexdigest()
    assert built['harness_sha256'] == hashlib.sha256(bind(args.build/'replay.c') + bind(args.build/'Core.c')).hexdigest()
    for name, digest in built['executables_sha256'].items():
        assert hashlib.sha256(bind(args.build/name)).hexdigest() == digest
    for name in ('build-state.json','replay.c','Core.c','runner-source.py','mortal.exe','invincible.exe'):
        shutil.copy2(args.build/name, output/name)
    f.O = output
    configure_fields(True, built['extra_cflags'])
    f.validate_reference()
    buttons, coverage = stream(args.seed)
    input_chunks = chunks(buttons, coverage)
    (output/'input-plan.json').write_text(json.dumps(dict(blocks=coverage,chunks=input_chunks), indent=2)+'\n')
    bind(output/'input-plan.json')
    cases = []
    tasks = [(match,scenario,'movement',False,args.seed,c['end']-c['start'],None,
              buttons[c['start']:c['end']],f'diagonal-c{index:02}-')
             for match in args.matches for scenario in args.scenarios for index,c in enumerate(input_chunks)]
    with ProcessPoolExecutor(max_workers=args.workers,initializer=init_worker,
                             initargs=(str(output),f.PRIMARY,f.WATCH)) as pool:
        futures = {pool.submit(f.run_case,*task):index for index,task in enumerate(tasks)}
        for future in as_completed(futures):
            result = future.result()
            cases.append((futures[future],result))
            (output/'progress.json').write_text(json.dumps(dict(cases=[r for _,r in sorted(cases)]),indent=2)+'\n')
            print(result['case'],result['matching_updates'],result['first_difference'],result['reference_unavailable'],flush=True)
    ordered = [r for _,r in sorted(cases)]
    passed = all(r['first_difference'] is None and r['reference_unavailable'] is None
                 and r['compared_updates'] == r['requested_updates'] for r in ordered)
    bind(Path(__file__))
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    result = dict(passed=passed,prototype=True,host_core_only=True,runtime_integrated=False,
                  original_ROM_executed=True,mid_bout_resynchronization=False,seed=args.seed,
                  directional_combinations=coverage,input_chunks=input_chunks,
                  independent_case_restarts=True,updates_per_stream=len(buttons),cases=ordered,
                  matching_updates=sum(r['matching_updates'] for r in ordered),
                  source_sha256=built['source_sha256'],build=built,source_bindings=bindings,
                  AVR_SPI_timing_verified=False,whole_bout_pacing_verified=False,ship_eligible=False)
    (output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS' if passed else 'FAIL',len(ordered),'cases;',result['matching_updates'],'matching updates',flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
