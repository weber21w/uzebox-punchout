#!/usr/bin/env python3
"""Execute the actual v107 assembly macro bodies in a small timing model.

This checks instruction effects and timestamps, not linked AVR machine code.
Only the straight-line subset used by the harness is supported; unknown
instructions and memory/I/O accesses fail closed.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/PunchOutSpiRasterHarness.inc"
CYCLES = {"in": 1, "out": 1, "ld": 2, "st": 2, "lpm": 3,
          "movw": 1, "nop": 1}


def macro(name):
    source = re.sub(r"/\*.*?\*/", "", SOURCE.read_text(), flags=re.S)
    body = source.split(f".macro {name} ", 1)[1].split("\n", 1)[1]
    body = body.split(".endm", 1)[0]
    lines = [line.strip() for line in body.splitlines() if line.strip()]

    def expand(start, nested=False):
        result = []
        i = start
        while i < len(lines):
            line = lines[i]
            i += 1
            if line == ".endr":
                assert nested
                return result, i
            if line.startswith(".rept "):
                repeated, i = expand(i, True)
                result.extend(repeated * int(line.split()[1]))
            else:
                assert not line.startswith("."), line
                result.append(line)
        assert not nested, "unterminated repeat"
        return result, i

    return expand(0)[0]


def execute(active, tail, seed):
    # Discontinuous rows, including low-byte carry, expose bad pointer swaps.
    rows = [0x100 + ((tile * 491 + seed * 79) % 0xE000) for tile in range(31)]
    flash = {}
    expected = []
    for tile, base in enumerate(rows):
        pixels = [(seed + tile * 13 + x * 7) & 255 for x in range(8)]
        for x, value in enumerate(pixels):
            assert base + x not in flash
            flash[base + x] = value
        if tile < 30:
            expected.extend(pixels)
    pointers = [byte for p in rows[1:] for byte in (p & 255, p >> 8)]
    payload = [(seed * 17 + i * 29) & 255 for i in range(67)]
    registers = {f"r{i}": 0 for i in range(32)}
    registers["r18"] = 0xFF
    registers["r24"] = 0
    registers["r30"], registers["r31"] = rows[0] & 255, rows[0] >> 8
    rx, pixels, reads, launches = [], [], [], []
    cycle = 0
    pending = 0
    launched_at = -24  # caller primes byte 0 before entry
    y = 0

    for instruction in active + tail:
        parts = instruction.replace(",", " ").split()
        op, args = parts[0], parts[1:]
        assert op in CYCLES, instruction
        if op == "in":
            assert args == ["r19", "\\spi_io"]
            assert pending is not None, "read without a transfer"
            assert cycle - launched_at >= 20, (cycle, launched_at)
            registers["r19"] = payload[pending]
            reads.append(cycle)
            pending = None
        elif op == "out":
            port, reg = args
            if port == "\\spi_io":
                assert pending is None, "overlapping SPI transfer"
                pending = len(reads)
                assert pending < len(payload), "reads beyond the scanline"
                launched_at = cycle
                launches.append(cycle)
            else:
                assert port == "\\video_io"
                pixels.append((cycle, registers[reg]))
        elif op == "ld":
            reg, pointer = args
            assert pointer == "Y+"
            registers[reg] = pointers[y]
            y += 1
        elif op == "st":
            assert args == ["X+", "r19"]
            rx.append(registers["r19"])
        elif op == "lpm":
            assert args == ["r20", "Z+"]
            z = registers["r30"] | registers["r31"] << 8
            registers["r20"] = flash[z]
            z += 1
            registers["r30"], registers["r31"] = z & 255, z >> 8
        elif op == "movw":
            assert args == ["r30", "r22"]
            registers["r30"] = registers["r22"]
            registers["r31"] = registers["r23"]
        cycle += CYCLES[op]

    assert [t for t, _ in pixels[:240]] == list(range(5, 1440, 6))
    assert [value for _, value in pixels[:240]] == expected
    assert pixels[240:] == [(1440, 0)], "blank must immediately follow video"
    assert rx == payload and pending is None
    assert y == 60 and len(reads) == 67 and len(launches) == 66
    assert reads[:60] == list(range(0, 1440, 24))
    assert reads[60:] == list(range(1441, 1588, 21))
    assert cycle == 1588 and 1820 - cycle == 232
    return cycle


def main():
    active = macro("PO_SPI_BG_ACTIVE")
    tail = macro("PO_SPI_BG_WORST_TAIL")
    # Exact count also bounds flash cost: all supported instructions are 1 word.
    assert sum(CYCLES[x.split()[0]] for x in active) == 1440
    assert 2 * (len(active) + len(tail)) == 1962
    for seed in range(224):
        execute(active, tail, seed)
    # Verify that the checker detects early reads and an extra SPI launch.
    for bad_active, bad_tail in ((active, [x for x in tail if x != "nop"]),
                                  (active, tail + ["out \\spi_io, r18"])):
        try:
            execute(bad_active, bad_tail, 0)
        except AssertionError:
            pass
        else:
            raise AssertionError("corrupt schedule was accepted")
    print("PASS: 224 synthetic rows; 240 correct flash-tile pixels at 6 clocks/pixel")
    print("PASS: tile pointer changes and low-byte carries preserve pixel cadence")
    print("PASS: all 67 SPI bytes stored in order; no extra transfer; bus ends idle")
    print("PASS: launch-to-read delay >=20 clocks; 232 wrapper clocks remain")
    print("PASS: early-read and extra-transfer mutations rejected")


if __name__ == "__main__":
    main()
