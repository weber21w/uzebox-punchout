#!/usr/bin/env python3
"""Verify the custom video-entry ABI, exact accesses and primed SPI contract."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

from generate_native_pair_raster_v139 import encode, lookup
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativePairRaster_Active'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args();folder = ROOT / f'build/native-pair-raster-{args.compiler}-v139'
    output = folder / 'contract.json';output.write_text('{"passed":false,"ship_eligible":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    parent = json.loads(bind(folder / 'validation.json'));assert parent['passed']
    for path, h in parent['source_bindings'].items():bind(path, h)
    program, symbols = load(folder / 'active.elf')
    clobbers = {17, 19, 20, 21, 26, 27, 28, 29, 30}
    saved = tuple(r for r in range(32) if r != 1 and r not in clobbers)
    rng = random.Random(0x46913902);digest = hashlib.sha256();cases = 0;early_rejected = 0
    for trial in range(257):
        mem = bytearray((i * 29 + trial) & 255 for i in range(65536))
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');mem[0x22] &= ~16
        src, rx, pal = (0x8f1 if trial & 1 else 0x900), (0xafe if trial & 1 else 0xa00), 0x100
        indices = [(i + trial) & 15 for i in range(240)];colors = list(rng.randbytes(16))
        raw = encode(indices);mem[src:src + 120] = raw;mem[pal:pal + 512] = lookup(colors)
        payload = rng.randbytes(61);image = bytearray(131072);base = 0xffe7;image[base:base + 61] = payload
        before = bytes(mem);bus = TimedSPI(image, mem)
        # Explicit custom-entry precondition. The full wrapper test separately
        # executes the real read command and priming instructions.
        bus.phase = 4;bus.address = base + 1;bus.reads = [base];bus.incoming = payload[0];bus.last_write = -17
        if trial == 256:bus.pending = (100, payload[0])
        regs = {r: rng.randrange(256) for r in range(32)}
        regs.update({1: 0, 17: 10, 26: rx & 255, 27: rx >> 8, 28: src & 255, 29: src >> 8, 31: pal >> 8})
        video = []
        def write(at, value, clock):
            bus.write(at, value, clock)
            if at == 0x28:video.append((clock, value))
        final = {}
        try:
            _, clocks, _, writes, reads = run(program, symbols[ENTRY], mem, 0, 0, 0, 0,
                registers=regs, registers_out=final, preserved_registers=saved, hardware_stack=True,
                io_read=bus.read, io_write=write, max_steps=3000)
        except AssertionError as error:
            assert trial == 256 and 'SPDR read before receive complete' in str(error), error
            early_rejected += 1;continue
        assert trial < 256 and clocks == 1448 and final[1] == 0 and final[17] == 0
        assert final[26] | final[27] << 8 == rx + 61
        assert final[28] | final[29] << 8 == src + 120
        assert final[31] == pal >> 8 and mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        assert video == [(6 + 6 * i, colors[value]) for i, value in enumerate(indices)] + [(1441, regs[24])]
        assert bus.pending is None and not bus.port & 16 and bus.reads == list(range(base, base + 61))
        assert mem[rx:rx + 61] == payload
        expected_reads = Counter(range(src, src + 120)) + Counter({0x4e: 61})
        for value in raw:expected_reads[pal + value] += 1;expected_reads[pal + 256 + value] += 1
        assert Counter(reads) == expected_reads, 'extra or missing source/palette/SPI read'
        assert Counter(writes) == Counter(range(rx, rx + 61)) + Counter({0x28: 241, 0x4e: 60})
        expected_mem = bytearray(before)
        for at in set(writes):expected_mem[at] = mem[at]
        assert mem == expected_mem
        digest.update(bytes(colors));digest.update(bytes(v for _, v in video));digest.update(payload);cases += 1
    assert cases == 256 and early_rejected == 1
    for path in (Path(__file__), ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/test_native_packet_raster.py',
                 ROOT / 'tools/generate_native_pair_raster_v139.py', ROOT / 'src/NativePairRaster.h'):
        bind(path)
    for path, h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    value = dict(passed=True, compiler=args.compiler, component_only=True, positive_cases=cases,
                 invalid_priming_test_model_rejections=early_rejected,
                 invalid_priming_rejected_by_runtime_ASM=False,
                 exact_custom_register_ABI_and_pointer_cursors=True,
                 exact_source_palette_receive_and_IO_access_counts=True,
                 r1_and_palette_high_page_and_stack_preserved=True,
                 active_internal_stack_bytes=0, active_cycles=1448,
                 no_source_or_palette_mutations=True, already_primed_SPI_state_supplied_by_test=True,
                 full_application_fit_verified=False, physical_raster_verified=False,
                 field469_verified=False, whole_bout_pacing_verified=False, ship_eligible=False,
                 result_sha256=digest.hexdigest(), source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS custom paired-raster contract', args.compiler, cases, 'cases +1 invalid priming model rejection', flush=True)


if __name__ == '__main__':main()
