# Lossless paired-row packets and linked decoder, v140

This checkpoint is progress toward live compressed row supply. It establishes
an exact packet representation and measures its expansion cost. The decoder
is experimental and is not selected by the production video engine. No new
playable UZE or full-game performance claim follows from these component tests.

## Packet and semantic colors

`tools/native_pair_row_v140.py` encodes an absolute 120-byte paired-color row.
The pairs use v139's alternating nibble order and preserve the full identity of
each `(normal, tired)` color. Blue/blue is semantic ID zero. Identical normal
RGB values with different tired RGB values remain different IDs.

A sparse packet contains fifteen LSB-first presence bitmap bytes, followed by
the corresponding literal pair bytes in row order. Its length is 15..119 bytes;
the bitmap popcount must equal length minus fifteen. An absent pair is zero.
Explicit zero-valued literals are legal. Length 120 unambiguously means a raw
120-byte row. The encoder selects raw when a sparse representation would be
120 bytes or longer. Dense or wide rows are never truncated, rejected for
exceeding a 61-byte transport, or silently substituted with different graphics.

## Historical color corpus

`tools/test_native_pair_row_corpus_v140.py` exhausts all 65,710 unique historical
v47 paired rows at all three alignments: 197,130 cases. Every encoded row is
decoded and both 240-pixel color channels are recovered exactly. This includes
2,993 unique source rows with coexisting distinct normal/tired identities that
share their normal RGB value. The historical corpus is a transport/color
fixture, not complete current-game content or a new original-ROM execution.

The maximum packet is 53 bytes in each alignment. Profile 1 reaches 53 bytes;
the other thirteen profiles reach 52 bytes. Thus at most 38 literal pairs occur
in this corpus. All 197,130 packets total 4,968,191 bytes; these alternative
historical rows are not a proposed resident SPI image. No allocation of them
within 131,072 bytes is claimed. The corpus result digest is
`a369278a358b0cb2c3819ef8dfe6ba53a2c90bbf658dd18841b80a9e5f06d752`.

## Actual ASM and caller contract

`src/NativePairRow.s` implements the public C declaration in
`src/NativePairRow.h`. The ABI is row25:24, packet23:22, length20, boolean24.
The linked code is 302 bytes under GCC7 and GCC16, with identical binary SHA256
`6d8cae4fc71bb37f2d17cd8c1b2cc7f4024b700ec547541fe9c1ff0c88fc436e`.
There is no static SRAM, SPI transaction, EEPROM access, or nested call. Only Y
is saved, using two stack bytes; caller/IRQ return frames are additional.

The caller disables interrupts and exclusively owns a stable packet and output.
Complete regions must lie in ATmega644 SRAM `[0x100,0x1100)`, be disjoint, and
have exclusive ends at most entry SP minus one. The last check keeps both
regions below the two saved-Y bytes and the live caller stack. The routine
rejects invalid lengths/ranges/aliasing before packet access and validates all
fifteen bitmap bytes before writing output. Rejection leaves SRAM and output
unchanged; guard SP reads and preflight bitmap reads are still permitted.

`tools/test_native_pair_row_v140.py` passes 15,391 actual linked-AVR cases per
compiler, 30,782 combined. It checks:

- Every bitmap byte in every one of fifteen positions, with random literals
  including opaque zero and both missing/extra literal rejection.
- All 256 raw pair codes at all 120 positions; all 121 nonzero counts, including
  canonical dense fallback and malformed sparse popcounts across all bytes.
- Every invalid length, full pointer high-byte domains and low-byte carries,
  overlap in both directions, exact adjacency, SRAM and saved-stack edges.
- A separately compiled caller of the public header, ABI/r1/SP, exact read and
  write counts, source immutability, and guards over the entire test memory.
- 686 historical rows spanning every profile and alignment, with every profile's
  largest packet explicitly included.

Seed is `0x46914001`. Both result digests are
`9eca718f848eab679ba6916d67ae1d787c5261e0c073585f11e13a1af9431520`.
Final tests explicitly use the caller's interrupts-disabled precondition.

For the standard source-before-output pointer ordering, executed costs are
1,064 plus literal count cycles for sparse packets and 594 cycles for raw rows.
Reversing the disjoint region order adds three cycles. A 53-byte sparse packet
therefore takes 1,102 cycles. Ordinary strict LTO/GC/relax public-core-plus-decoder
links allocate 30,776/GCC7 and 31,192/GCC16 bytes; the decoder remains byte-exact.
Those links omit the full renderer, graphics, kernel/audio/HUD/crowd/menu and
producer. They do not establish full application flash or SRAM fit.

## Decision and remaining work

The 53-byte maximum fits v139's 61-byte acquisition capacity for this historical
corpus, but acquiring bytes is not enough. The existing prototype wrapper has
156 spare cycles at the relevant line boundary. Even the theoretical 120 output
stores alone cost 240 cycles, before reads or decoding. The measured generic
expander is much more expensive. Therefore full-row expansion after v139's
active loop is rejected as a real-time integration plan. This decoder is not
added to that timing path.

Next work must avoid rebuilding an entire 120-byte row in that interval, for
example by consuming compressed structure during timed output or by establishing
a measured fused/scatter/reuse schedule. Any chosen method still needs a real
AVR producer, exact current graphics/PPU ordering, complete memory and stack
ownership, physical timing, field-469 entry, and whole-bout gameplay tests.
The historical sparsity bound is not an admission rule for full game content.

The inherited executed-ROM mechanics evidence is retained, with no new ROM
execution in this checkpoint. Production `PO_NATIVE_VIDEO` remains zero and
the shipping `dist/128k/PUNCHOUT.UZE` remains byte-identical. Final delivery must
still be one padded UZE containing its dependency payload, with no EEPROM or
runtime SD-card sidecar. The full objective remains active and incomplete.

## Reproduction

Run from the PunchOut directory:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_pair_row_corpus_v140.py
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_pair_row_v140.py --compiler avr
AVR_BIN=/home/datastream/toolchains/avr-gcc-16.1.0-x64-linux/bin PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_pair_row_v140.py --compiler gcc16
PYTHONDONTWRITEBYTECODE=1 python3 tools/audit_native_pair_row_v140.py
```

The aggregate report is `build/native-pair-row-verification-v140.json`. It
checks inherited bindings as well as the new source, compiler outputs, corpus,
costs, scope flags and unchanged release. Earlier audited sources/results remain
frozen. The first 15,270-case executions passed; the final suites then added
121 malformed full-popcount cases and made the disabled-interrupt precondition
explicit, and were rerun to terminal success. No test was restarted due to an
observation timeout.
