"""Verify each SPI-resident ring palette and the linked AVR restore routine."""
import hashlib
import json
import os
import random
import struct
import zlib
from pathlib import Path

from ring_palette_resource import extract_palette
from pose_avr_test_cpu import load, run

R = Path(__file__).resolve().parents[1]
O = Path(os.environ.get('PUNCHOUT_PROBE_DIR', str(R / 'default/training-runtime')))
_, expected = extract_palette((R / 'default/playable/ring_assets.h').read_text())
assert len(expected) == 324
program, symbols = load(O / 'Playable.elf')
# The tiny AVR test interpreter does not model GCC's shared stack-frame
# prologue/epilogue. Exercise the actual routine body with a reserved frame;
# the shared reader's calling convention is checked separately.
entry = symbols['ring_restore']
body = entry + 12
assert program[entry + 8][0] == 'jmp'
program = dict(program)
program[entry] = ('jmp', [], 4, body)
memset_call = next(address for address in sorted(program)
                   if entry <= address < entry + 512
                   and program[address][0] == 'call'
                   and program[address][3] == symbols['memset'])
end = memset_call + program[memset_call][2]
flash = (O / 'Playable.bin').read_bytes()
cartridge = (O / 'PUNCHOUT.UZE').read_bytes()
size = struct.unpack_from('<I', cartridge, 8)[0]
assert len(flash) == size and cartridge[512:512 + size] == flash
assert zlib.crc32(flash) == struct.unpack_from('<I', cartridge, 334)[0]
storage = symbols['po_storage'] & 65535
palette = (storage + 255) & 0xff00
body_palette = symbols['po_palette'] & 65535
epoch = symbols['po_epoch'] & 65535
assert 32 <= (storage & 255) <= 64
rng = random.Random(1710)
tested = []
for match in range(14):
    fight = (O / f'PF{match:02}.DAT').read_bytes()
    sector, count = struct.unpack_from('<HH', cartridge, 61952 + 8 + match * 4)
    assert cartridge[sector * 512:(sector + count) * 512] == fight, match
    size = struct.unpack_from('<I', fight, 4)[0]
    assert size == len(fight) and size % 512 == 0
    assert fight[-324:] == expected, match
    address = 32768 + size - 324
    assert 65536 <= address and address + 324 <= 131072, (match, address)
    common_offset = struct.unpack_from('<I', fight, 44)[0] - 32768
    assert size - 324 >= common_offset + 7168, (match, 'overwritten by ring')
    spi = bytearray(131072)
    spi[32768:32768 + size] = fight
    # Model the already-expanded ring at the former common-data location.
    spi[32768 + common_offset:32768 + common_offset + 7168] = bytes([0x5a]) * 7168
    for interrupt in (False, True):
        memory = bytearray(rng.randbytes(4096));memory[epoch] = 255
        calls = []
        def read_into(regs, ram):
            source = regs[24] * 65536 + regs[22] + (regs[23] << 8)
            target = regs[20] + (regs[21] << 8)
            length = regs[18] + (regs[19] << 8)
            calls.append((source, target, length))
            ram[target:target + length] = spi[source:source + length]
            if interrupt and len(calls) == 1:
                # A raster interrupt invalidates the first transfer.
                ram[target:target + length] = bytes([0xa5]) * length
                ram[epoch] = 0
            regs[18] = regs[19] = 0
            regs[24], regs[25] = 0x37, 0xff
            end = target + length
            regs[26], regs[27] = end & 255, end >> 8
        _, cycles, _, _, _ = run(program, entry, memory, 0, 0, 0, epoch,
                                 registers={28: 0, 29: 3},
                                 preserved_registers=(), stop_pc=end, flash=flash,
                                 call_hooks={symbols['SpiRamReadInto']: read_into})
        assert memory[palette + 64:palette + 172] == expected[:108], match
        assert memory[palette - 192:palette - 84] == expected[108:216], match
        assert memory[body_palette + 64:body_palette + 172] == expected[216:], match
        assert len(calls) == 4 + interrupt, (match, calls)
        tested.append(dict(match=match, epoch_retry=interrupt, cycles=cycles))

report = dict(passed=True, fights=14, original_colors_per_fight=324,
              avr_cases=len(tested), ring_overlap_checked=True,
              scope='Linked restore body with a simulated stack frame and SPI reads.',
              elf_sha256=hashlib.sha256((O / 'Playable.elf').read_bytes()).hexdigest(),
              cartridge_sha256=hashlib.sha256(cartridge).hexdigest())
(O / 'fight-ring-palette-validation.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
