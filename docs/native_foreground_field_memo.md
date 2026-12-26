# Foreground key reuse within one immutable field (v93)

`NativeFieldForegroundMemo.s` reuses the exact ordered foreground key on an
adjacent row when the existing assembly event generator proves that no sprite
starts, ends or changes its 8x16 half there. It also checks the full resolved
viewport, sprite height, both banks, match, OAM pointer, mapper version/epoch,
current admission and sequential Y. Fine Y still advances through the normal
actor decoder. Every semantic row and command is still composed.

The key remains at row-work offsets 34..340. Glyph classification uses 0..33;
the decoded program uses 0..15; the row key uses 341..347. Thus their existing
lifetimes preserve this buffer. Ten formerly dead mapper bytes at 388..397
hold an event pointer, validity, last Y, height, length, epoch and banks.
The two glyph memos, group masks, mapper high bits and reader cache retain
their existing locations. A cache hit writes no key bytes.

`NativeFightEvents` extends the 13-byte stream state with an 18-byte event
bitmap, for 31 caller-owned bytes. Its job remains 21 bytes. The bitmap is
generated from actual immutable OAM on every preparation. Begin clears the
memo pointer/validity every time; the runner then installs the new event
pointer. There is no reuse across changed OAM, background, image or fields.
An unexpected output destination invalidates the old memo before forwarding
to the original producer, including destinations overlapping the key.

`generate_native_event_rows.py` derives the new stream runner, mapper Begin
and traversal body from their unchanged v92 sources. It changes only context
setup, three invalidation bytes and the foreground call. The callback/Push,
source cache, all record data, fonts, graphics selection, inputs and gameplay
clock remain unchanged. No new static SRAM buffer or SPI allocation is added.
The concurrent row/hash arenas remain 448 bytes each. The extra caller state
is 18 bytes; complete application memory/IRQ fit is still unproved.

## Verification

Both compilers pass 13,464 direct memo calls across 589 fields: 7,495 hits and
5,969 misses, including ten invalid-entry cases. Results match both the
executed original assembly foreground routine and an independent ordered-key
oracle. Actual event-generator output is independently checked against sprite
start/half/end boundaries. Coverage includes all 256 sprite-Y values, both
heights, group and X edges, flips, all 61 foreground sprites, viewport splits,
nonconsecutive calls, overlapping fallback output and 4,096 seeded sequence
keys (seed `0x4699301`). ABI, canaries, allowed RAM accesses, immutable input
and no key writes on hits pass. Peak standalone stack is 19 bytes.

The cross-compiler result digest is
`9aa67c29c9de1a617316e7c04d5be61fa140d969cd335b83f9e5ceebfdab07ef`.
Nonconsecutive sparse unit calls have extra miss overhead; this optimization
targets contiguous immutable traversal, not arbitrary call-order speedups.

The complete native stream pipeline is rerun on both compilers: all fourteen
match configurations in both colors cold/warm, four referee display/color
pairs cold/warm, all 25 command-batch sizes, segmented-packet/arena guards,
the maximum batch in reclaimed command SRAM, and a separate instruction-fault
replay. Actual foreground bytes, 144 observed semantic rows, final command/
cache SPI image and field metadata match the independent references. Main
output hashes and all SPI traces are identical to v92. The instruction observer
also verifies the new bitmap pointer and cleared memo at each command Begin.

Guard tests additionally reject output/batch/reader-cache aliases inside the
new event-state tail. The instruction-fault replay expires epoch/open at the
actual fast-path return instruction. The complete preparation rejects, keeps
the field output unchanged and restores command capacity. This is failure
detection, not proof of a physical IRQ/admission schedule. No function call is
intercepted or replaced by these observers.

## Timing and remaining work

| Sandman capacity 90, clocks | GCC 7.3 cold | GCC 7.3 warm | GCC 16.1 cold | GCC 16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| v92 complete preparation | 1,222,725 | 574,192 | 1,187,238 | 574,764 |
| v93 complete preparation | 1,204,341 | 555,808 | 1,168,975 | 556,501 |
| Clocks saved | 18,384 | 18,384 | 18,263 | 18,263 |

Warm preparation improves 3.20%/3.18%. Original foreground-key self time falls
from 43,078 to 5,975 clocks; memo self time is 12,686/12,677. The additional
event setup and orchestration reduce the complete-pass gain. Full profiles
sum exactly to root clocks. Observed roster stack remains 216/221 bytes and
referee stack 284/301. Every selected main case improves, but this is not
whole-game pacing coverage.

SPI traffic is unchanged: Sandman cold 13,994 byte transfers and warm 4,266;
their 16-clock serial floors remain 223,904/68,256. Actual warm preparation
is still about 556,000 clocks, far above the optimistic 124,440-clock window.
Remaining repeated coordinator, glyph, mapper and metadata work still needs
reduction/assembly conversion. Cold foreground/cache traffic also remains
over budget. No field handoff or update timing was relaxed to obtain the gain.

Loaded component sections are 63,418/63,058 bytes, extents 65,308/64,908, with
two initialized data bytes and 35 BSS bytes. Original calibrated native
fonts/maps/bridges are byte-identical. These 64-KiB component links exclude
the complete game core, original font, frontend/audio/full ISR, deployment/
boot constraints and concurrent stack. They do not establish final app fit.
Performance-critical C still remains. Production selects `PO_NATIVE_VIDEO=0`.

All fourteen resident images remain 131,072 bytes, minimum 20,791 free and
Sandman 30,758 free. The prior source-bound original-ROM Mac movement proof
remains current; this adds key/cache fuzzing, not new ROM gameplay or rendered
pixels. Complete Working/Present, IRQ/SPI admission, target fit, physical field
469, live HUD/crowd, original rendered output, all game states and normal/SLOW
whole bouts remain required.

Goal ACTIVE / INCOMPLETE. No new release. `dist/128k/PUNCHOUT.UZE` is unchanged,
SHA256 `d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution must stay one padded `.uze` with packrom `dependency=`
embedded assets, no EEPROM and no runtime SD sidecars.
