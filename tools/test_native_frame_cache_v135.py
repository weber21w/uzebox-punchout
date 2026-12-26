#!/usr/bin/env python3
"""Execute every resident script byte, cache namespaces, guards and IRQ retry."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct

from generate_native_resident_frame_scripts_v134 import describe
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
VM, SP = 0x500, 4351


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'prepared', 'output'):parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args();out = args.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {};rng = random.Random(0x46913501)

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    PRG = bind(ROOT / 'assets/punchout.nes')[16:131088]
    images, layouts, banks = {}, {}, {}
    for match in range(14):
        folder = ROOT / 'build/native-immutable-reuse-allocated-v113'
        images[match] = bind(folder / f'fight-{match:02}.bin')
        layouts[match] = json.loads(bind(folder / f'fight-{match:02}.json'))
        assert len(images[match]) == 131072 and hashlib.sha256(images[match]).hexdigest() == layouts[match]['sha256']
    for bank in range(6):
        _, begin, end, data = describe(bind(ROOT / f'src/PunchOutBank{bank}FrameCommands.c').decode())
        banks[bank] = begin, end, data
    counts, timings, stacks = Counter(), Counter(), Counter()
    digest = hashlib.sha256();fault = None;fault_seen = False

    class Target:
        def __init__(self, folder, cached):
            self.cached = cached
            value = json.loads(bind(folder / 'validation.json'));assert value['passed']
            for path, expected in value['source_bindings'].items():
                if path in bindings:assert bindings[path] == expected
                else:bind(path, expected)
            bind(folder / 'core.elf');self.program, self.symbols = load(folder / 'core.elf')
            self.flash = bind(folder / 'core.bin').ljust(65536, b'\0');assert len(self.flash) == 65536
            self.ds, self.de, self.be = (self.symbols[n] & 65535 for n in ('__data_start', '__data_end', '__bss_end'))
            self.mac_names = ('cached_match', 'lo', 'hi', 'base', 'bytes', 'block', 'valid', 'native_map')
            self.mac_widths = (1, 2, 2, 2, 16, 4, 1, 4)

        def mac_state(self):
            return tuple(bytes(self.mem[self.symbols[n] & 65535:(self.symbols[n] & 65535) + width])
                         for n, width in zip(self.mac_names, self.mac_widths))

        def begin(self, match, epoch=77):
            self.match = match;self.mem = bytearray(65536);self.clock = 0
            self.mem[0x5d:0x5f] = SP.to_bytes(2, 'little');self.mem[0x22] = 0xb5
            self.mem[self.ds:self.de] = self.flash[self.symbols['__data_load_start']:self.symbols['__data_load_start'] + self.de - self.ds]
            self.mem[VM - 16:VM + 60] = b'\xa5' * 76;self.mem[VM + 20] = 0
            self.mem[self.symbols['po_epoch'] & 65535] = epoch
            self.mem[self.symbols['po_opponent'] & 65535] = match
            self.bus = CacheSPI(bytearray(images[match]), self.mem)
            self.call('PO_TableReset', {})
            self.call('PO_TableByte', {24: 0, 25: 0xc0})

        def call(self, name, arguments):
            nonlocal fault_seen
            regs = {r: rng.randrange(256) for r in (*range(2, 18), 28, 29)};regs.update(arguments);final = {}
            origin = self.clock;at_start = len(self.bus.reads);helper_return = None
            before = bytes(self.mem);mac = self.mac_state()

            def inject():
                nonlocal fault_seen
                if fault_seen:return
                fault_seen = True
                if fault[0] == 'owner':self.mem[self.symbols['po_opponent'] & 65535] ^= 1
                else:
                    address = self.symbols['po_epoch'] & 65535
                    self.mem[address] = (self.mem[address] + 1) & 255

            def observe():
                if name == 'PO_NativeFrameScript_Read' and len(self.bus.reads) > at_start:
                    assert self.mem[VM + 20] == 0, 'Cache published during a physical transfer'
                if fault and isinstance(fault[1], int) and len(self.bus.reads) - at_start >= fault[1]:inject()

            def read(address, t):
                value = self.bus.read(address, origin + t);observe();return value

            def write(address, value, t):
                self.bus.write(address, value, origin + t);observe()

            def instruction(pc, t, r, mm):
                nonlocal helper_return
                if not fault or not isinstance(fault[1], str):return
                sp = mm[0x5d] | mm[0x5e] << 8
                if pc == self.symbols['PO_NativeFrameScript_ReadBlock']:
                    helper_return = (((mm[sp + 1] << 8) | mm[sp + 2]) * 2, sp + 2)
                if fault[1] == 'helper-return' and helper_return == (pc, sp):inject()

            _, cost, _, writes, reads = run(self.program, self.symbols[name], self.mem, 0, 0, 0, 0,
                registers=regs, registers_out=final, flash=self.flash, hardware_stack=True,
                io_read=read, io_write=write, instruction_hook=instruction if fault else None, max_steps=100000)
            self.clock += cost + 32
            assert final[1] == 0 and all(final[r] == regs[r] for r in (*range(2, 18), 28, 29)), (name, 'ABI')
            assert self.mem[0x5d:0x5f] == SP.to_bytes(2, 'little')
            allowed = set(range(0x20, 0x60)) | set(range(0xd00, SP + 1))
            if name == 'PO_NativeFrameScript_Read':
                allowed |= set(range(VM + 20, VM + 40)) | {self.symbols['po_error'] & 65535}
                assert self.mac_state() == mac, 'Shared Mac/page cache was changed'
                assert self.mem[VM:VM + 20] == before[VM:VM + 20]
                assert self.mem[VM + 40:VM + 44] == before[VM + 40:VM + 44]
            else:allowed |= set(range(self.ds, self.be))
            readable = allowed | set(range(self.ds, self.be)) | set(range(VM, VM + 44))
            assert set(writes) <= allowed and set(reads) <= readable, (name, set(writes) - allowed, set(reads) - readable)
            assert self.mem[VM - 16:VM] == b'\xa5' * 16 and self.mem[VM + 44:VM + 60] == b'\xa5' * 16
            assert not self.bus.stores and self.bus.port & 16 and self.bus.pending is None and self.bus.pending_store is None
            stack = [p for p in writes if p >= 0xd00]
            stacks[name] = max(stacks[name], SP + 1 - min(stack) if stack else 0)
            count = len(self.bus.reads) - at_start
            timings[name + '-clocks'] += cost;timings[name + '-calls'] += 1
            if name == 'PO_NativeFrameScript_Read':timings['hit' if count == 0 else 'miss'] += 1
            return final[24], cost, count

        def query(self, start, length, pc, null=False):
            self.mem[VM + 3:VM + 6] = bytes((length,)) + struct.pack('<H', start)
            return self.call('PO_NativeFrameScript_Read', {24: 0 if null else VM & 255, 25: 0 if null else VM >> 8, 22: pc})

        def verify(self):
            assert not self.bus.stores and bytes(self.bus.image) == images[self.match]
            if self.mem[VM + 20] == 183:
                owner = self.mem[VM + 21];address = int.from_bytes(self.mem[VM + 22:VM + 24], 'little')
                assert owner == self.mem[self.symbols['po_opponent'] & 65535] and not address & 15 and 0x8000 <= address < 0xa000
                bank = layouts[self.match]['opponent_ROM_bank']['bank']
                assert self.mem[VM + 24:VM + 40] == PRG[bank * 8192 + address - 0x8000:bank * 8192 + address - 0x8000 + 16]

    old, new = Target(args.baseline, False), Target(args.prepared, True)
    for match in range(14):
        old.begin(match);new.begin(match)
        begin, end, data = banks[layouts[match]['opponent_ROM_bank']['bank']]
        for offset, expected in enumerate(data):
            address = begin + offset;start = begin + offset // 255 * 255
            actual, _, _ = old.call('PO_TableByte', {24: address & 255, 25: address >> 8})
            result, _, _ = new.query(start, min(255, end - start), address - start)
            assert result == actual == expected, (match, address, result, actual, expected)
            new.verify();counts['resident-script-byte'] += 1
            digest.update(struct.pack('<BHB', match, address, result))
            if address & 15 == 0:
                value, _, reads = new.call('PO_TableByte', {24: 0, 25: 0xc0})
                assert reads == 0, 'Frame lookup evicted the previously warm Mac block'
                assert old.call('PO_TableByte', {24: 0, 25: 0xc0})[0] == value
                counts['interleaved-Mac-cache-hit'] += 1
        print('PASS every resident frame-script byte', match, len(data), flush=True)
    assert counts['resident-script-byte'] == 31405
    new.begin(0)
    for start, length, pc, null in ((0, 255, 0, False), (0x8b5f, 0, 0, False),
                                   (0x8b5f, 1, 1, False), (0x8b5f, 255, 255, False),
                                   (0x8b5f, 255, 0, True)):
        before = bytes(new.mem[VM:VM + 44]);reads = len(new.bus.reads)
        result, _, count = new.query(start, length, pc, null)
        assert result == 0 and count == 0 and len(new.bus.reads) == reads
        assert new.mem[VM + 20:VM + 44] == before[20:44]
        counts['stream-guard'] += 1
    for start, pc in ((0x7fff, 0), (0xa000, 0), (0x9fff, 1), (0xffff, 1)):
        new.begin(0);assert new.query(start, 255, pc)[0] == 0
        assert new.mem[new.symbols['po_error'] & 65535] == 31 and new.mem[VM + 20] == 0
        counts['private-domain-guard'] += 1
    # Same virtual address with a different image/match must not reuse data.
    new.begin(0);assert new.query(0x8b60, 16, 0)[0] == PRG[0xb60]
    saved = bytes(new.mem[VM + 20:VM + 40])
    for match in range(1, 14):
        new.begin(match);new.mem[VM + 20:VM + 40] = saved
        bank = layouts[match]['opponent_ROM_bank']['bank']
        result, _, reads = new.query(0x8b60, 16, 0)
        assert reads and result == PRG[bank * 8192 + 0xb60]
        new.verify();counts['selected-match-namespace'] += 1
    # The original reader accepts the complete owner byte, not just the
    # fourteen canonical image indices. Keep that namespace domain intact.
    for owner in range(256):
        old.begin(0);new.begin(0)
        for target in (old, new):target.mem[target.symbols['po_opponent'] & 65535] = owner
        reference = old.call('PO_TableByte', {24: 0x63, 25: 0x8b})[0]
        result, _, reads = new.query(0x8b60, 16, 3)
        assert reads and result == reference == PRG[0xb63]
        assert new.mem[VM + 21] == owner
        assert new.query(0x8b60, 16, 3)[2] == 0
        new.verify();counts['all-owner-byte-values'] += 1
    for epoch in (77, 255):
        for position in (1, 2, 3, 10, 18, 'helper-return'):
            new.begin(0, epoch);fault, fault_seen = ('epoch', position), False
            result, _, reads = new.query(0x8b60, 16, 3)
            assert fault_seen and result == PRG[0xb63]
            fault = None;new.verify();counts['epoch-retry-or-completed-owned-data'] += 1
        for position in (10, 'helper-return'):
            new.begin(0, epoch);fault, fault_seen = ('owner', position), False
            assert new.query(0x8b60, 16, 3)[0] == 0 and fault_seen
            assert new.mem[VM + 20] == 0 and new.mem[new.symbols['po_error'] & 65535] == 31
            fault = None;new.begin(0, epoch);assert new.query(0x8b60, 16, 3)[0] == PRG[0xb63]
            new.verify();counts['owner-rejection-and-fresh-recovery'] += 1
    for path in (Path(__file__), ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/native_cache_spi.py',
                 ROOT / 'tools/generate_native_frame_cache_v135.py', ROOT / 'src/NativeFrameScriptCache.h',
                 ROOT / 'src/NativeFrameScriptCache.s'):
        bind(path)
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, component_only=True, ship_eligible=False, goal_complete=False,
                 actual_linked_reference_reader_and_ASM_and_kernel_SPI=True,
                 all31405_resident_script_bytes_match_reference_and_original_ROM=True,
                 exact_full_block_and_selected_match_key=True, cache_payload_original_ROM_checked=True,
                 all256_owner_byte_values_preserved=True, ready_zero_during_all_physical_reads=True,
                 all_injections_reached=True, shared_Mac_cache_unchanged_and_still_hits=True,
                 only_inactive_capture_bytes20_to39_written=True, physical_ABI_stack_zero_register_bounds_verified=True,
                 no_SPI_writes_or_image_changes=True, cases=sum(counts.values()), counts=dict(counts),
                 timing=dict(timings), maximum_stack_bytes=dict(stacks), result_sha256=digest.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('PASS owned frame cache', dict(counts), dict(stacks), flush=True)


if __name__ == '__main__':main()
