# Hybrid direct-source raster checkpoint (v56)

An isolated native raster can now read a subset of TR47 literals directly,
using a mask, and read complete 22-byte rows for everything else. Both paths
keep the existing **1,523-clock pixel body**, six-clock pixels, 77-clock actor
entry, and complete native ISR timing. This is not selected by the playable
target and is not a new cartridge release.

## Source classification and exact erasing

`PunchOutNativeDirectRaster_Plan` classifies a validated literal span:

- `RAW`: prefix zero, length 22, bank-contained physical read.
- `MASKED`: the literal ends by byte 19, a 19-byte read beginning before its
  zero prefix stays within one SPI bank, and the complete 64-pixel source
  window covers every omitted erase cell.
- `EXPAND`: the caller must supply a complete 22-byte expanded source.
- `ZERO`: the caller must supply a shared complete zero row.

Malformed input leaves the output unchanged. No cache, SPI writes or
publication are provided by this classifier. It accepts canvas X16..143,
normal erase cursors0..48 and wide cursors0..64.

The masked entry reads the first 19 encoded bytes and synthesizes seven blue
pixels. Its bitmap zeros every byte outside the original literal, so poison
bytes before/after a packed literal cannot paint pixels. RGB index zero must
be blue on all three lookup pages. It omits exactly 28 erase cells, all of
which the complete source overwrites:

- Normal: erase start+20 through start+47.
- Wide: erase start+4 through start+31; the right edge208..223 is still erased.

The full entry retains the original erase program and complete22-byte input.
Neither path changes the 64-pixel RGB result, including the final XOR pixel.
The special KO strip still uses its original pixels and output times.

## Ten-byte commands without extra line clocks

The experimental command ABI is
`OP(i), A(i-1), B(i-1), trim(i)` (3+3+3+1 bytes). It cannot be supplied to
the old nine-byte reader. Two 152-record buffers would grow by304 bytes.
The trim value for a complete source is21; its flash mask also carries the
full-path dispatch bit. A masked source uses its actual TR47 window code.
The three planar mask pages occupy768 flash bytes.

Nine command bytes arrive during the pixel body. A final dummy transfer
launches the trim receive and stays pending through the actor call. The
last work NOP saves the old framebuffer base in `r0:r1`. Actor code must
leave that pair untouched. After the actor call, receiving trim into `r2`
replaces one of the old three buffer-swap instructions. The other two now
swap using `r0:r1`; the total remains three clocks.

The real mixer loads all masks in its existing5+8 padding clocks. Its other
three padding clocks restore the field erase gap. GPIOR2 temporarily parks
incoming A-X while the old third mask is still live, preventing the following
metadata read from clobbering A-X. The first field trim and erase gap are two
caller-owned field bytes and must be published atomically with the front.
They use explicit fixture-only SRAM addresses in this component; these are
not a whole-game SRAM allocation.

The last offscreen actor draw must use `po_native_blank`, an exact77-clock
blank that closes CS after sufficient receive time. Other empty actor rows
can also use it. The ordinary full/dual drawing entries remain unchanged.
The two pixel bodies are laid out on opposite sides of the loop head so
RJMPs fit. An upper-row branch island and earlier black-color load preserve
the original upper-row/first-body alignment; the field test executes these
instructions rather than assuming their timing.

## Verification scope

`test_native_direct_hybrid.py` passes under GCC7.3 and GCC16.1. Each run has:

- 1,304 linked AVR pixel-body cases:825 masked and479 complete, all254 TR47
  windows, both SPI banks, normal/wide erase positions, every body Y, both
  KO paths, and legal bank-edge reads. Exact RGB, write/erase masks, actor
  command registers, source-bank behavior and pixel times are checked.
- A complete CALL+77-clock blank actor stub, the three-clock receive/swap,
  and the16-clock mask/erase-gap padding replacement, with completed-transfer
  SPI and minimum receive gap17. No guessed early SPI reads are accepted.
- 3,710,464 host C planner queries, including exhaustive geometry and4,096
  deterministic boundary/malformed cases, plus1,024 actual AVR planner
  calls with physical stack, guards, ABI and atomic failures.

Planner maximums are282/214 clocks,16/8 bytes of component stack and500/388
bytes of linked test text. The standalone pixel/protocol test binary is
5,376 bytes including masks, alignment and harness; it is not a whole-target
delta or flash-fit result.

`test_native_direct_video.py` then links the **actual mixer and HSYNC**, the
hidden row seed, upper palette/crowd paths, both bodies, and the real existing
actor font. Three complete192-line fields cover normal erase, wide KO, a
different wide cursor, and crowd PCM including divider expiry and wrap.
Every video value/time, sync edge, audio value/time and total cycle count
matches the existing native nine-byte ISR: **352,833 clocks** each. Physical
stack restores correctly; receive gap remains17. Actor entries are blank in
these synthetic pixel fixtures. A CFG audit separately checks1,144 existing
font entry names /10,073 reachable instructions and156 extension names /
1,442 instructions never touch `r0:r1`.

The hybrid ISR/font component has29,184 bytes of text versus25,982 for its
reference, a3,202-byte increase. This excludes the complete core, loader,
current extension-font link, outer interrupt frame and frontend. It does not
prove original-ROM gameplay pixels, full flash/SRAM fit or whole-bout pacing.

## Cache and integration remain required

`probe_native_hybrid_cache.py` applies the real C classifier to every original
base opponent pose under normal48 and wide64 erase policies, including every
cross-policy pose pair. It does not cover all erase policies or native Mac/
referee composite extras. Sandman still reaches122 hard rows in one pose and
238 across a pair. At24 bytes per slot (22 source bytes+two-byte ID), plus
304 bytes of command growth, that pair exceeds the current5,068 free bytes
by948 bytes, before pinning/replacement/alignment/zero-source overhead.
The direct subset therefore does not justify a two-field cache.

A single-field cache has a universal source-count bound of144, but its
preparation ownership, retained tags, cold costs and complete CPU deadline
must be implemented and measured. Reusing storage after the previous raster
finishes is only valid if all preparation completes before the next raster.
The optimistic nominal60Hz allowance is124,440 clocks outside this measured
ISR, before outer interrupt overhead and gameplay; that is not a proven
preparation budget. No unconditional cache rewrite is selected here.

The remaining goal still includes the correct unobserved native compositions,
full current target link and SRAM/stack, actual ROM fuzz through the native
frontend, original field469 handoff with live HUD/crowd/gameplay, round-two/
three returns and normal/SLOW whole-bout pacing. Final distribution remains
one padded `PUNCHOUT.UZE` with packrom `dependency=` embedded assets, no
EEPROM and no runtime sidecars. The release is unchanged.

Run `python3 tools/verify_native_v56.py` for the checkpoint/source audit.
