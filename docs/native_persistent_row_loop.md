# Persistent assembly field traversal (v94)

`NativeFightRowsLoop.s` implements the complete immutable Visit loop in AVR
assembly and shares the existing checked row body. The loop keeps one frame
for all 144 rows, rather than calling the public row entry on every row.
The original source is copied once and its Y remains unchanged. Phase-zero
fallback input and phase-one composed output use the same internal row.
Every row is still composed and supplied to the real callback.

The persistent frame is 60 bytes. Offsets 1..45 retain the original body;
46..53 hold the copied source, 54..57 the context/callback pointers, 58..59
capacity and 60 the field epoch. The original body does not use register 13,
which selects the field return path. All helpers preserve it under the AVR
callee ABI. The single-row public entries explicitly select their original
epilogue, including the exceptional 16-byte private program for an output
aliasing the beginning of row scratch.

The first field row uses full validation; subsequent rows use the existing
immutable continuation rules. Epoch/open are checked before and after both
callbacks and after row composition, using the field's original epoch. Wide
phase-zero IDs are rejected before composing. The exact body retains its own
admission and commit checks. The field path consumes its internal composed
row directly, avoiding the eleven-byte final copy. Failure does not call the
next callback or publish a field; the stream runner restores command capacity
and leaves field output unchanged.

`generate_native_row_loop.py` derives the implementation from the unchanged
v93 row body. It adds the field loop, return-mode selection and copy bypass.
It does not replace glyph selection, mapper/foreground logic, actor decoding,
edge checks, fonts, source cache, Push, gameplay, input or clocks. The former
C Visit is retained as source and in the bound v93 reference ELF, and is
omitted from the new candidate. No static buffer, SPI allocation or caller
state is added. The v93 31-byte event context and two 448-byte arenas remain.

## Verification

Both compilers execute the full native pipeline across all fourteen match
configurations, both colors, cold/warm, referee display/color pairs, all 25
batch sizes and the packed legacy SRAM reservation. Actual foreground bytes,
all semantic rows, the complete final command/cache SPI image and field
metadata match the independent references. Main output hashes and all SPI
traces are unchanged from v93. No function call is intercepted or replaced.

Additional callback tests reject at eight Y boundaries in both phases with
actual callback rejection, epoch change and window closure (48 cases), plus
a wide fallback ID injected immediately after the phase-zero return. Existing
transfer failures and the CPU expiry at a foreground-memo hit are retained.
The full preparation rejects, restores stack/capacity and preserves field
output. These are failure-detection checks, not physical IRQ admission proof.

The original checked public row entry is differentially fuzzed against its
executed v93 counterpart: captured and synthetic fields, changed row order,
invalid geometry, entry admission and output/work alias boundaries. Each
rejected output is checked against its own pre-call bytes. This comparison is
old/new assembly, with the prior C-equivalence proof retained in the binding
chain; it is not new executed-ROM movement coverage.

## Performance, stack cost and limits

| Sandman capacity 90 | GCC 7.3 cold | GCC 7.3 warm | GCC 16.1 cold | GCC 16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| v93 total clocks | 1,204,341 | 555,808 | 1,168,975 | 556,501 |
| v94 total clocks | 1,174,617 | 526,084 | 1,138,374 | 525,900 |
| Clocks saved | 29,724 | 29,724 | 30,601 | 30,601 |

Warm preparation improves 5.35%/5.50%; cold improves 2.47%/2.62%. The shared
row body's self time falls from about 94k to 73k clocks. The C loop and its
admission helper are replaced by about 20k clocks of assembly loop work;
the surrounding runner also has less work. Complete profiles sum to root
clocks. These are component measurements, not full-game speed or bouts.

Keeping the frame live during Push increases stack use on deep source misses.
Observed roster stack rises from 216/221 to 247/243 bytes. This tradeoff must
be included in the eventual complete target/IRQ stack proof; the field loop
does not establish that bound. The selected referee peak falls from 284/301
to 273/288 bytes, so a single stack delta cannot describe the whole call graph.
Public row scratch/output alias behavior is
kept separately from the internal field frame's lifetime.

Loaded component sections are 63,568/63,214 bytes, with extents 65,308/64,908,
two initialized data bytes and 35 BSS bytes. Native font/map/bridge bytes are
unchanged at calibrated addresses. These 64-KiB component links exclude the
complete game core, original font, actual frontend/audio/full ISR, boot and
deployment limits and concurrent stack. They do not prove final app fit.
Performance-critical C still remains in orchestration, glyph and metadata
paths. Production still selects `PO_NATIVE_VIDEO=0`.

SPI traffic is unchanged: Sandman cold 13,994 transfers, warm 4,266; serial
floors 223,904/68,256. Actual warm preparation is still about 526,000 clocks,
above the optimistic 124,440-clock window, and cold traffic alone exceeds it.
Further repeated-work and traffic reduction remains required. No handoff or
game-update timing was relaxed to obtain this improvement.

All fourteen images remain 131,072 bytes, minimum 20,791 free and Sandman
30,758 free. The prior original-ROM Mac movement evidence remains current.
Complete Working/Present, IRQ/SPI admission, target fit, physical field 469,
live HUD/crowd, original rendered output, all game states and normal/SLOW
whole-bout pacing remain to be verified. No new ROM gameplay or raster pixel
proof is claimed here.

Goal ACTIVE / INCOMPLETE. Release `dist/128k/PUNCHOUT.UZE` is unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution must remain one padded `.uze` with packrom `dependency=`
assets, no EEPROM and no runtime SD sidecars.
