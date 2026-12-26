#!/usr/bin/env python3
"""Compare native C890 with executed ROM for catalogued graphics selectors.

Persistent fight co-simulation is covered separately. Here all three record
families are tested with both flag paths and deterministic OAM/position
patterns, including absolute $02xx,X accesses that cross into $0300.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import random

from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import make_memory, read_headers
from mini6502 import CPU
from test_native_oam_host import Shadow, build

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seed', type=lambda value: int(value, 0), default=0x4694910)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path):
        raw = path.read_bytes()
        bindings[str(path.resolve())] = hashlib.sha256(raw).hexdigest()
        return raw

    for path in (Path(__file__), ROOT/'tools/test_native_oam_host.py',
                 ROOT/'tools/extract_live_fight_graphics_states.py',
                 ROOT/'tools/extract_chr_graphics.py', ROOT/'tools/mini6502.py',
                 ROOT/'src/PunchOutNativeOAM.c', ROOT/'src/PunchOutNativeOAM.h',
                 ROOT/'src/PunchOutNativeOAM.inc', ROOT/'src/PunchOutNativeContact.h',
                 ROOT/'src/PlayableStorage.h', ROOT/'tools/generate_native_oam.py',
                 ROOT/'assets/punchout.nes',
                 ROOT/'docs/live_fight_graphics_selectors.csv',
                 ROOT/'docs/live_fight_graphics_selector_profiles.csv'):
        bind(path)
    libs = []
    for packed in (False, True):
        directory = out/('packed' if packed else 'logical')
        directory.mkdir(exist_ok=True)
        libs.append(build(directory, packed))
        for name in ('oam.so', 'oam.c', 'uzebox.h'):
            bind(directory/name)
    selectors = list(csv.DictReader((ROOT/'docs/live_fight_graphics_selectors.csv').open()))
    profiles = {int(row['raw_match'], 16): int(row['selector_map_id']) for row in
                csv.DictReader((ROOT/'docs/live_fight_graphics_selector_profiles.csv').open())}
    rom = read_ines(ROOT/'assets/punchout.nes')
    rng = random.Random(a.seed)
    fixtures = bytearray()
    index = []
    executed = set()
    crosses = Counter()
    cases = []
    rejected = []
    timeouts = []
    unretained = []
    # The historical catalogue calls a zero-filled pointer "ok" if its
    # baseline emulator call happens to return. Such a slot is not a ROM
    # graphics record: it dereferences RAM/MMIO. Report it explicitly rather
    # than treating baseline termination as proof of a valid selector.
    excluded = [dict(selector_map_id=int(row['selector_map_id']),
                     selector=int(row['a1'], 16),
                     record_pointer=int(row['pose_record_ptr'], 16))
                for row in selectors if row['status'] == 'ok' and not
                0x8000 <= int(row['pose_record_ptr'], 16) < 0xa000]
    patterns = ('reset', 'low-y', 'mixed', 'wrapped-position')
    for header in read_headers(rom.prg):
        baseline = make_memory(rom.prg, header)
        valid = [row for row in selectors if row['status'] == 'ok' and
                 0x8000 <= int(row['pose_record_ptr'], 16) < 0xa000 and
                 int(row['selector_map_id']) == profiles[header.raw_match]]
        count = 0
        for row in valid:
            selector = int(row['a1'], 16)
            for flags in (0, 1, 0x80, 0x81):
                for pattern in patterns:
                    memory = bytearray(baseline)
                    memory[0xa0] = flags
                    memory[0xa1] = selector
                    if pattern != 'reset':
                        memory[0x200:0x300] = rng.randbytes(256)
                        memory[0x300:0x310] = rng.randbytes(16)
                        if pattern == 'low-y':
                            memory[0x200:0x300:4] = bytes([0x10])*64
                        elif pattern == 'wrapped-position':
                            memory[0xb0:0xb2] = b'\xf9\xfe'
                    before = bytes(memory[:2048])
                    shadows = [Shadow(lib, before, packed) for packed, lib in zip((False, True), libs)]
                    cpu = CPU(memory)
                    original_read = cpu.rd

                    class UnsupportedData(Exception):
                        pass

                    class UnretainedData(Exception):
                        pass

                    def checked_read(address):
                        if 0x2000 <= address < 0x8000:
                            raise UnsupportedData(address)
                        if address < 0x2000 and not (memory[pc] in (0x60, 0x68, 0x28, 0x40)
                                and 0x100 <= address < 0x200):
                            logical = address & 2047
                            if not (logical < 0x100 or 0x200 <= logical < 0x400 or
                                    logical == 0x410 or 0x4d0 <= logical < 0x600):
                                raise UnretainedData(address)
                        return original_read(address)

                    cpu.rd = checked_read
                    cpu.pc = 0xc890
                    crossing = set()
                    unsupported = None
                    unretained_data = None
                    timed_out = False
                    for steps in range(100000):
                        pc = cpu.pc
                        executed.add(pc)
                        # Absolute indexed loads/stores in this lift use X.
                        if memory[pc] in (0xbd, 0x9d):
                            base = memory[pc+1] | memory[pc+2] << 8
                            if 0x200 <= base < 0x300 and base+cpu.x >= 0x300:
                                crossing.add((pc, base+cpu.x))
                        try:
                            running = cpu.step()
                        except UnsupportedData as error:
                            unsupported = dict(match=header.raw_match,
                                selector=selector, flags=flags, pattern=pattern,
                                first_unsupported_address=error.args[0], pc=pc)
                            break
                        except UnretainedData as error:
                            unretained_data = dict(match=header.raw_match,
                                selector=selector, flags=flags, pattern=pattern,
                                first_unretained_address=error.args[0], pc=pc)
                            break
                        if not running:
                            break
                    else:
                        timed_out = True
                    tag = (header.opponent, selector, flags, pattern)
                    want = bytes(memory[:2048])
                    for shadow in shadows:
                        status = shadow.update()
                        if unretained_data:
                            # Full logical RAM can read these bytes, but an
                            # indirect 6502-stack read has no native-call
                            # equivalent. This is outside the fidelity corpus.
                            if shadow.packed:
                                assert status == 3, (tag, status)
                        elif timed_out:
                            assert status in (2, 3), (tag, shadow.packed, status)
                        else:
                            assert status == (3 if unsupported else 0), (tag, shadow.packed, status)
                        if unsupported is None and unretained_data is None and not timed_out:
                            shadow.check(want, tag)
                    if unretained_data:
                        unretained.append(unretained_data)
                        continue
                    if timed_out:
                        timeouts.append(dict(match=header.raw_match, selector=selector,
                            flags=flags, pattern=pattern, instruction_limit=100000,
                            native_status=status))
                        continue
                    if unsupported is not None:
                        rejected.append(unsupported)
                        continue
                    for pc, address in crossing:
                        crosses[f'{pc:04x}:{address:04x}'] += 1
                    # Keep one reset per selector/flag and every crossing case
                    # for real AVR replay; host verifies all four patterns.
                    if pattern == 'reset' or crossing:
                        at = len(fixtures)
                        fixtures.extend(before+want)
                        index.append(dict(match=header.raw_match,
                            profile='selector-'+pattern, field=count, offset=at,
                            flags=flags, selector=selector, bank=header.body_bank))
                    count += 1
        cases.append(dict(match=header.raw_match, opponent=header.opponent,
                          valid_selectors=len(valid), calls_per_layout=count))
        print('PASS selectors', cases[-1], flush=True)
    assert crosses, 'Absolute OAM-to-clock-RAM crossing was not exercised'
    for name, raw in (('fixtures.bin', fixtures),
                      ('fixtures.json', (json.dumps(index, indent=2)+'\n').encode())):
        (out/name).write_bytes(raw)
        bind(out/name)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False,
        ship_eligible=False, original_ROM_executed=True,
        catalogued_ROM_record_selectors_only=True,
        excluded_non_ROM_record_slots=excluded, seed=a.seed,
        rejected_unsupported_data_cases=rejected,
        ROM_instruction_limit_cases=timeouts,
        rejected_unretained_data_cases=unretained,
        patterns=list(patterns), flags=[0, 1, 128, 129],
        packed_and_logical_RAM_verified=True, AVR_timing_verified=False,
        hardware_6502_stack_page_compared=False,
        calls_per_layout=sum(item['calls_per_layout'] for item in cases),
        fixtures=len(index), absolute_OAM_crossings=dict(crosses),
        executed_instruction_addresses=sorted(executed), cases=cases,
        source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS', report['calls_per_layout'], 'calls per layout;',
          len(crosses), 'distinct absolute OAM cross-page accesses', flush=True)


if __name__ == '__main__':
    main()
