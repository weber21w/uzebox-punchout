"""Test the linked shared SPI reader's ABI, addresses and epoch retries."""
import hashlib
import json
import os
import random
import struct
import zlib
from pathlib import Path

from pose_avr_test_cpu import load, run

R = Path(__file__).resolve().parents[1]
O = Path(os.environ.get('PUNCHOUT_PROBE_DIR', str(R / 'default/training-runtime')))
program, symbols = load(O / 'Playable.elf')
flash = (O / 'Playable.bin').read_bytes()
cartridge = (O / 'PUNCHOUT.UZE').read_bytes()
size = struct.unpack_from('<I', cartridge, 8)[0]
assert len(flash) == size and cartridge[512:512 + size] == flash
assert zlib.crc32(flash) == struct.unpack_from('<I', cartridge, 334)[0]
epoch_address = symbols['po_epoch'] & 65535
rng = random.Random(4102)
spi = bytes(rng.randbytes(4 * 65536))
checked = 0
retry_cases = 0
for address in (0, 15, 0x7fff, 0xfffe, 0x10000, 0x1fffc, 0x20003, 0x2ffff, 0x30000):
    for count in (0, 1, 4, 6, 16, 17, 256, 512, 768):
        for interruptions in (0, 1, 3):
            destination = 0x400
            memory = bytearray(rng.randbytes(4096))
            memory[epoch_address] = 254  # Exercise the counter wraparound.
            before = memory[:]
            calls = []

            def read_into(regs, ram):
                bank = regs[24]
                offset = regs[22] | regs[23] << 8
                target = regs[20] | regs[21] << 8
                length = regs[18] | regs[19] << 8
                assert (bank << 16 | offset, target, length) == (address, destination, count)
                calls.append((bank, offset, length))
                payload = spi[address:address + count]
                if len(calls) <= interruptions:
                    # Model a raster interrupt corrupting the partial transfer.
                    ram[target:target + length] = bytes([0xa5]) * length
                    ram[epoch_address] = (ram[epoch_address] + 1) & 255
                else:
                    ram[target:target + length] = payload
                # Kernel's documented clobbers; Z, r0 and r20..r23 survive.
                regs[18] = regs[19] = 0
                regs[24], regs[25] = 0x37, 0xff
                end = target + length
                regs[26], regs[27] = end & 255, end >> 8

            run(program, symbols['scene_read'], memory,
                (address >> 16) & 255, address & 255, 0, epoch_address,
                registers={23: (address >> 8) & 255, 25: (address >> 24) & 255,
                           20: destination & 255, 21: destination >> 8,
                           18: count & 255, 19: count >> 8},
                flash=flash, call_hooks={symbols['SpiRamReadInto']: read_into})
            expected_calls = interruptions + 1 if count else 0
            assert len(calls) == expected_calls
            if count:
                before[destination:destination + count] = spi[address:address + count]
                before[epoch_address] = (254 + interruptions) & 255
                retry_cases += bool(interruptions)
            assert memory == before, (address, count, interruptions)
            checked += 1

report = dict(
    passed=True, cases=checked, retry_cases=retry_cases, abi_preserved=True,
    scope='Linked AVR reader with SPI hardware modeled and epoch interruptions injected.',
    elf_sha256=hashlib.sha256((O / 'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256(cartridge).hexdigest())
(O / 'shared-spi-reader-validation.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
