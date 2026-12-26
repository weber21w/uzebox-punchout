#!/usr/bin/env python3
"""Execute specialized mixed-source assembly; runtime dispatch is NOT modeled."""
import random
import re

import generate_spi_span_harness as gen
import compile_spi_fight_literal_spans as spans

CYCLES = {"lpm": 3, "ld": 2, "st": 2, "pop": 2, "adiw": 2,
          "movw": 1, "in": 1, "out": 1, "nop": 1}


def execute(code, shape, seed=0, size=67):
    covered = {x for left, length in shape for x in range(left, left + length)}
    rows = [0x100 + ((i * 491 + seed * 79) % 0xE000) for i in range(31)]
    flash = {base + x: (seed + i * 13 + x * 7) & 255
             for i, base in enumerate(rows) for x in range(8)}
    literals = [(x * 19 + seed + 101) & 255 for x in sorted(covered)]
    literal_by_x = dict(zip(sorted(covered), literals))
    expected = [literal_by_x[x] if x in covered else flash[rows[x // 8] + x % 8]
                for x in range(240)]
    stack = [v for p in rows[1:] for v in (p & 255, p >> 8)]
    incoming = [(i * 29 + seed * 17) & 255 for i in range(size)]
    reg = {f"r{i}": 0 for i in range(32)}
    reg["r30"], reg["r31"] = rows[0] & 255, rows[0] >> 8
    received, launches, output = [], [], []
    rx = []
    cycle = y = sp = 0
    pending = 0
    launched_at = -24
    unstored = False
    for line in code:
        op, *args = line.replace(",", " ").split()
        assert op in CYCLES, line
        if op == "lpm":
            assert args == ["r20", "Z+"]
            z = reg["r30"] | reg["r31"] << 8
            reg["r20"] = flash[z]
            z += 1
            reg["r30"], reg["r31"] = z & 255, z >> 8
        elif op == "ld":
            assert args == ["r20", "Y+"]
            reg["r20"] = literals[y]
            y += 1
        elif op == "pop":
            assert args[0] in ("r22", "r23")
            reg[args[0]] = stack[sp]
            sp += 1
        elif op == "adiw":
            assert args[0] == "r30" and 0 <= int(args[1]) <= 63
            z = (reg["r30"] | reg["r31"] << 8) + int(args[1])
            reg["r30"], reg["r31"] = z & 255, z >> 8
        elif op == "movw":
            assert args == ["r30", "r22"]
            reg["r30"], reg["r31"] = reg["r22"], reg["r23"]
        elif op == "in":
            assert args == ["r19", "\\spi_io"]
            assert pending is not None and cycle - launched_at >= 20
            assert not unstored, "overwrote received byte before storing it"
            reg["r19"] = incoming[pending]
            pending = None
            unstored = True
            received.append(cycle)
        elif op == "st":
            assert args == ["X+", "r19"] and unstored
            rx.append(reg["r19"])
            unstored = False
        elif op == "out":
            if args[0] == "\\spi_io":
                assert args[1] == "r18" and pending is None
                pending = len(received)
                assert pending < size, "launched beyond scanline"
                launched_at = cycle
                launches.append(cycle)
            else:
                assert args[0] == "\\video_io"
                output.append((cycle, reg[args[1]]))
        cycle += CYCLES[op]
    assert output == list(zip(range(5, 1440, 6), expected)) + [(1440, 0)]
    assert y == len(literals) and sp == 60
    assert rx == incoming and pending is None and not unstored
    assert len(launches) == size - 1 and len(received) == size
    assert cycle <= 1820, cycle
    return cycle


def must_reject(code, shape, size=67):
    try:
        execute(code, shape, size=size)
    except (AssertionError, KeyError, IndexError):
        return
    raise AssertionError("invalid assembly accepted")


def main():
    assert gen.SOURCE.read_text() == gen.source_text(), "generated assembly is stale"
    source = re.sub(r"/\*.*?\*/", "", gen.SOURCE.read_text(), flags=re.S)
    actual = [s.strip() for s in source.splitlines() if s.strip() and not s.startswith(".")]
    for seed in range(224):
        execute(actual, gen.EXAMPLE, seed)

    # Every possible single-span position and length, including one-pixel
    # spans and both screen edges, not only the recovered rectangle shapes.
    shapes = {()}
    for length in range(1, 65):
        for x in range(241 - length):
            shapes.add(((x, length),))
    corpus = spans.compile_states(gen.ROOT / "docs/live_fight_stream_oam_states.csv")
    for state in corpus:
        for line in state.lines:
            shapes.add(tuple((s.x, s.length) for s in line))
    maximum = 0
    for shape in sorted(shapes):
        maximum = max(maximum, execute(gen.generate(shape), shape))

    # Short prefetches must terminate, including while literals continue to draw.
    for size in range(1, 68):
        for shape in ((), gen.EXAMPLE, ((0, 64),), ((176, 64),)):
            execute(gen.generate(shape, size), shape, size=size)

    rng = random.Random(108)
    for _ in range(224):
        execute(actual, gen.EXAMPLE, rng.randrange(65536))
    # Wrong source, wrong background resume, early reads, late black, overread.
    must_reject(["lpm r20, Z+" if s == "ld r20, Y+" else s for s in actual], gen.EXAMPLE)
    must_reject(["adiw r30, 0" if s.startswith("adiw") else s for s in actual], gen.EXAMPLE)
    must_reject(["in r19, \\spi_io"] + actual, gen.EXAMPLE)
    must_reject([s for s in actual if s != "out \\video_io, r24"], gen.EXAMPLE)
    must_reject(actual + ["out \\spi_io, r18"], gen.EXAMPLE)
    print(f"PASS: {len(shapes)} span shapes; all single-span positions/lengths and recovered corpus")
    print("PASS: mixed flash/RAM pixels, tile carries, exact six-clock output and immediate blanking")
    print("PASS: payload lengths 1..67; SPI delay >=20 clocks; no lost bytes or extra launch")
    print(f"PASS: worst specialized body {maximum} clocks; {1820 - maximum} clocks remain before wrapper")
    print(f"INFO: example expansion {2 * len(actual)} flash bytes; span positions are compile-time constants")
    print("PASS: source, pointer, SPI, blanking and overread mutations rejected")


if __name__ == "__main__":
    main()
