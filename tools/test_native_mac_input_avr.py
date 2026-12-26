#!/usr/bin/env python3
"""Execute ASM/C stable controller semantics against the original 6502 ROM.

The oracle executes $AFC4/$8121; it does not reproduce their source logic.
Short staggered direction histories and arbitrary pending events are included.
This proves the two input routines, not the downstream Mac script or pacing.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import tool
from mini6502 import CPU
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
SIZE = 0x600
RAM = 0x400


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--fuzz-cases', type=int, default=8192)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    rng = random.Random(0x4698301)
    rom = bind(ROOT/'assets/punchout.nes')
    assert rom[:4] == b'NES\x1a' and rom[4] == 8 and not rom[6] & 4
    prg = rom[16:16+131072]
    base = bytearray(65536)
    base[0x8000:0xa000] = prg[11*8192:12*8192]
    base[0xa000:] = prg[13*8192:]
    assert base[0xafc4:0xafc8] == bytes.fromhex('a5d0290f')
    assert base[0x8121:0x8125] == bytes.fromhex('a550f061')
    stub = out/'uzebox.h'
    stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    flags = ['-mmcu=atmega644', '-Os', '-flto', '-ffunction-sections', '-fdata-sections',
             '-I'+str(out), '-I'+str(ROOT/'src')]
    objects = []
    for name in ('PunchOutInput.c', 'NativeMacInput.s'):
        path = ROOT/'src'/name
        bind(path)
        obj = out/(path.stem+'.o')
        extra = (['-DPO_Input_Poll=PO_ReferenceInput_Poll',
                  '-DPO_Input_SelectFight=PO_ReferenceInput_SelectFight'] if path.suffix == '.c'
                 else ['-x', 'assembler-with-cpp'])
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(path), '-o', str(obj)], check=True)
        objects.append(obj)
    entries = [prefix+name for prefix in ('PO_ReferenceInput_', 'PO_NativeMacInput_')
               for name in ('Poll', 'SelectFight')]
    elf, binary = out/'input.elf', out/'input.bin'
    roots = ','.join('-u,'+name for name in entries)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-flto', '-nostdlib',
                    '-Wl,--relax,--gc-sections,-e,PO_NativeMacInput_Poll,'+roots,
                    *map(str, objects), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    program, symbols = load(elf)
    flash = bind(binary).ljust(65536, b'\0')
    bind(elf)
    compiler = subprocess.check_output([tool('avr-gcc'), '--version'], text=True).splitlines()[0]
    stats = {entry: dict(calls=0, total_clocks=0, maximum_clocks=0, maximum_stack_bytes=0)
             for entry in entries}
    kinds = {}
    case_count = rom_cases = boundary_cases = staggered_sequences = 0
    input_digest = hashlib.sha256()
    result_digest = hashlib.sha256()

    def check(mode, buttons, state, kind, size=SIZE, pointer=RAM):
        nonlocal case_count, rom_cases, boundary_cases
        assert len(state) == SIZE
        expected = None
        if size >= (0xdc if mode == 0 else 0x349):
            memory = bytearray(base)
            memory[:SIZE] = state
            if mode == 0:
                memory[0xd0] = buttons
            CPU(memory).call(0xafc4 if mode == 0 else 0x8121)
            expected = bytes(memory[:SIZE])
            rom_cases += 1
        else:
            expected = bytes(state)
            boundary_cases += 1
        mode_name = 'Poll' if mode == 0 else 'SelectFight'
        results = []
        for prefix in ('PO_ReferenceInput_', 'PO_NativeMacInput_'):
            entry = prefix+mode_name
            memory = bytearray(65536)
            memory[pointer-16:pointer+SIZE+16] = b'\xa5'*(SIZE+32)
            memory[pointer:pointer+SIZE] = state
            memory[0x5d:0x5f] = (4351).to_bytes(2, 'little')
            registers = {r: rng.randrange(256) for r in (*range(2,18),28,29)}
            registers.update({24:pointer&255, 25:pointer>>8, 22:size&255, 23:size>>8, 20:buttons})
            final = {}
            _, clocks, _, writes, reads = run(program, symbols[entry], memory, 0, 0, 0, 0,
                registers=registers, registers_out=final, flash=flash, hardware_stack=True, max_steps=10000)
            assert final[1] == 0 and all(final[r] == registers[r] for r in (*range(2,18),28,29)), (entry, 'ABI')
            assert memory[0x5d:0x5f] == (4351).to_bytes(2, 'little'), (entry, 'SP')
            allowed = set(range(pointer,pointer+SIZE)) | set(range(0x20,0x60)) | set(range(0xf00,4352))
            assert set(writes) <= allowed and set(reads) <= allowed, (entry, 'bounds')
            assert memory[pointer-16:pointer] == b'\xa5'*16
            assert memory[pointer+SIZE:pointer+SIZE+16] == b'\xa5'*16
            actual = bytes(memory[pointer:pointer+SIZE])
            # The original 6502 hardware return stack is not game RAM state.
            comparable = lambda value: value[:0x100]+value[0x200:]
            if comparable(actual) != comparable(expected):
                (out/'failure-input.bin').write_bytes(state)
                (out/'failure-ROM.bin').write_bytes(expected)
                (out/'failure-AVR.bin').write_bytes(actual)
                diff = next(i for i in (*range(0x100), *range(0x200,SIZE)) if actual[i] != expected[i])
                failure = dict(case=case_count, kind=kind, mode=mode, buttons=buttons,
                               size=size, pointer=pointer, entry=entry, address=diff,
                               actual=actual[diff], expected=expected[diff])
                (out/'failure.json').write_text(json.dumps(failure, indent=2)+'\n')
                raise AssertionError(failure)
            results.append(actual)
            metric = stats[entry]
            metric['calls'] += 1
            metric['total_clocks'] += clocks
            metric['maximum_clocks'] = max(metric['maximum_clocks'], clocks)
            stack = [at for at in writes if at >= 0xf00]
            metric['maximum_stack_bytes'] = max(metric['maximum_stack_bytes'], 4352-min(stack) if stack else 0)
        assert results[0] == results[1], (kind, 'C/ASM full RAM including unused 6502 stack region')
        input_digest.update(struct.pack('<BBHH', mode, buttons, size, pointer)+state)
        result_digest.update(results[1])
        case_count += 1
        kinds[kind] = kinds.get(kind,0)+1
        if case_count % 4096 == 0:
            print('PASS ROM/C/ASM Mac input', case_count, flush=True)
        return bytearray(results[1])

    # Full byte button masks, equal/release/change/repress history in active,
    # guarding and high-bit guarding states. Each tick runs poll then select.
    for status in (1, 7, 0x87):
        for buttons in range(256):
            state = bytearray(SIZE)
            state[0x50] = status
            for value in (0, buttons, buttons, buttons^15, buttons^15, 0, 0, buttons, buttons):
                state = check(0, value, state, 'button-history')
                state = check(1, value, state, 'button-history')

    # Original consumption priority with independently pending groups. State
    # is independent for each case so earlier actions cannot hide branches.
    for status in (0, 1, 2, 7, 0x3f, 0x40, 0x81):
        for pending in range(16):
            for direction in range(16):
                for can_punch in (0, 1):
                    state = bytearray(SIZE)
                    state[0x50] = status
                    state[0xbc] = can_punch
                    state[0xd0] = state[0xd2] = direction
                    state[0x342] = (pending+direction)%4
                    state[0x348] = direction
                    state[0x6b] = direction&1
                    for bit, offset in enumerate((0xd3,0xd5,0xd7,0xd9)):
                        state[offset] = 0x81 if pending&(1<<bit) else 1
                    check(1, 0, state, 'pending-priority')

    # Both ordering directions at offsets -4..4 ticks. Both ordinary side
    # diagonals and Up+side combinations, with normal/tired/guard/busy gates.
    for side in (1,2):
        for vertical in (4,8):
            for delta in range(-4,5):
                for gate in ('normal','tired','guard','busy'):
                    state = bytearray(SIZE)
                    state[0x50] = 7 if gate == 'guard' else 1
                    state[0x51] = 0x80 if gate == 'busy' else 0
                    state[0xbc] = int(gate != 'tired')
                    side_on, vertical_on = 6+max(delta,0), 6+max(-delta,0)
                    for tick in range(24):
                        value = (side if side_on<=tick<18 else 0) | (vertical if vertical_on<=tick<18 else 0)
                        state = check(0,value,state,'staggered-diagonal')
                        state = check(1,value,state,'staggered-diagonal')
                    staggered_sequences += 1

    for i in range(args.fuzz_cases):
        state = bytearray(rng.randbytes(SIZE))
        state[0x50] = rng.choice((0,1,2,7,0x3f,0x40,0x81,0x87))
        state[0x51] = rng.choice((0,1,0x7f,0x80,0xff))
        state[0xbc] = rng.choice((0,1,0xff))
        state[0x342] = rng.choice((0,1,3,255))
        check(i&1, rng.randrange(256), state, 'seeded-state-fuzz', pointer=rng.choice((0x321,0x400,0x601)))

    # Non-ROM buffer guards: original C's exact size gate, including nonzero
    # high bytes. No access to game RAM is allowed below the minimum.
    for mode in (0,1):
        for size in (0,1,0xdb,0xdc,0xdd,0xff,0x100,0x348,0x349,0x34a,0xffff):
            state = bytearray(rng.randbytes(SIZE))
            state[0x50] = 1
            state[0x51] = 0
            check(mode,255,state,'buffer-size-boundaries',size=size)

    for path in (Path(__file__), ROOT/'src/NativeMacInput.h', ROOT/'src/PunchOutInput.h',
                 ROOT/'tools/mini6502.py', ROOT/'tools/pose_avr_test_cpu.py',
                 ROOT/'tools/avr_tools.py', stub):
        bind(path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False,
                  ship_eligible=False, compiler=compiler, seed=0x4698301,
                  cases=case_count, executed_ROM_cases=rom_cases,
                  C_only_buffer_guard_cases=boundary_cases, cases_by_kind=kinds,
                  staggered_diagonal_sequences=staggered_sequences,
                  seeded_state_fuzz_cases=args.fuzz_cases,
                  all_button_values=list(range(256)), actual_C_and_ASM_AVR=True,
                  original_ROM_entry_points=[0xafc4,0x8121],
                  stable_sample_history_and_human_action_selection_only=True,
                  ABI_RAM_bounds_and_stack_guards=True,
                  ASM_no_stack_or_static_or_SPI=True,
                  statistics=stats, input_stream_sha256=input_digest.hexdigest(),
                  result_stream_sha256=result_digest.hexdigest(),
                  downstream_Mac_script_and_animation_verified=False,
                  full_movement_mechanics_verified=False, field469_verified=False,
                  whole_bout_pacing_verified=False, source_bindings=bindings)
    assert all(stats[entry]['maximum_stack_bytes'] == 0 for entry in entries if 'NativeMac' in entry)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS original ROM/C/ASM input', case_count, 'cases;', rom_cases,
          'executed ROM;', staggered_sequences, 'staggered diagonal sequences', flush=True)
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    main()
