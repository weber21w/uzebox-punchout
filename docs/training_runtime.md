# Runtime training composition

Daytime and nighttime training use clean SPI backgrounds and transparent
original-ROM Doc/Mac poses. The scene compiler stores nine combined pose states
as deduplicated, trimmed rows; it stores no rendered animation frames.

The skyline and its black foundation move right together. Water rows 126..138
use seven depth-dependent speeds, increasing from three to six pixels per job
toward the viewer. Fence and pavement retain six pixels per job, behind the
stationary character positions. Water travel totals are multiples of each
row's texture period, preserving a seamless 80-job loop despite the differing
rates. Individual shifts remain rounded down to three-pixel triplets.
The original fence uses OAM slots 27..42; those sprites are baked into the clean
foreground layer and excluded from the Doc/Mac masks. This prevents the posts
from staying stationary while the pavement scrolls beneath them.
The offline OAM capture places the post shafts three pixels to the right of
their nametable bases. The compiler shifts those scenery sprites left three
pixels before baking them; a regression checks the gold shaft/base seam in
both scenes throughout the foreground's circular scroll.
This gives leftward travel matching the characters' facing. Original RGB332
colors and opaque sprite pixels are preserved. Scroll steps remain three-pixel
triplets, with a nominal 10-Hz drawing schedule rather than NES per-pixel timing.

The 160-line viewport shows source rows 48 through 207. It removes upper sky
and the lower road/border while retaining every original character pixel. Both
characters retain all their individual animation poses at the sampled cadence.
Ordinary scenes and fights retain their 232-line displays.

## Drawing and memory

The existing PSC2 player initializes a job in the paused fight's VM workspace,
then executes opcode 65531 to compose its rows. TrainingRow.s reuses CrowdBlend,
CrowdEncode, and epoch-safe SPI transfer helpers. A biased perfect lookup lets
the existing encoder produce all 256 scene indices. Fixed background triplets
keep their palette indices between profiles; only character spans need blending.

The compositor reads compact immutable assets from bank 0. It prepares one of
two 12,800-byte bank-1 buffers and publishes it after completion. Row reuse bits
skip rows already correct in that particular buffer. Eighty jobs form an even
480-field loop, preserving buffer alternation across wraparound. The nominal
six-field cadence retains every individual Doc and Mac pose while omitting
redundant intermediate jobs that the AVR could not sustain.

The row state and reuse bits occupy 53 bytes of existing VM workspace beginning
at core.ram+512. A separate, page-aligned 160-byte row-offset table also uses
this paused VM workspace; the linker verifies that it ends within the existing
816-byte allocation. The assembly indexes its SRAM page directly with the row
number, including when earlier rows were reused. Scene copy commands load its
skyline, water and foreground portions before composition. Constant runs share
an immutable pool rather than storing a full offset table for every job.
Preserved gameplay/RNG RAM is untouched. No permanent SRAM is
added; the playable build remains at 3,778 static bytes. The highest training
SPI address is 91,136 exclusive: an 89-KiB address span, fitting a 128-KiB chip.
The rest of the playable game still requires the existing 256-KiB configuration.

Startup renders one black line until the first buffer is complete. Zero rendered
lines would prevent the main loop's WaitVsync from receiving the video flag.
Normal raw scene transfers use stable SD-workspace bytes 384..511 instead of
IRQ-disposable scratch. Composition invalidates the raw animation cache, so the
player rewinds its unread remainder and reloads it before consuming commands.
The native intro inflater retains its original scratch path.

## Build and validation

The normal crowd build enables the runtime scene by default. The asset cache
records source/ROM hashes and is regenerated when its inputs change. Link-time
finalization writes SRAM destinations from the actual ELF symbols. Immutable
scene data must stay below 64 KiB so it cannot overlap bank-1 display buffers.

```text
python -B tools/build_crowd_playable.py --stage-training
python -B tools/test_training_runtime.py
python -B tools/test_training_water_scroll.py
PUNCHOUT_PROBE_DIR=default/training-runtime python -B tools/test_training_runtime_emulator.py
PUNCHOUT_PROBE_DIR=default/training-runtime python -B tools/test_training_nextfight.py
PUNCHOUT_PROBE_DIR=default/training-runtime python -B tools/test_crowd_playable.py --exercise --joe-fall --publication 0
PUNCHOUT_PROBE_DIR=default/training-runtime python -B tools/probe_joe_fall.py
PUNCHOUT_PROBE_DIR=default/training-runtime python -B tools/test_crowd_announcements.py
python -B tools/preview_training_runtime.py
python -B tools/publish_training_runtime.py
```

Use PowerShell's `$env:PUNCHOUT_PROBE_DIR` form on Windows. Tests access only the
dedicated PunchOut emulator on port 19001. The publisher verifies exact ELF and
cartridge hashes for row, emulator and fight reports, saves the prior crowd
release, and promotes the tested cartridge to default/PUNCHOUT.UZE.

Linked AVR tests cover rendered/reused rows, opacity, memory guards, ABI and IRQ
invalidation. A complete host replay compares every job with independent original
ROM layers. Live tests compare completed RGB buffers throughout both loops,
check the loop handoff, preserved gameplay/RNG bytes, zero playback SD reads,
1,820-cycle visible lines, next-matchup routing and restoration of display height.

The current build uses 61,382 flash bytes, leaving 58 bytes below the
61,440-byte application limit. The training integration originally cost 482
flash bytes; later crowd publication and punch-input fixes reclaimed 52 bytes. Further program
additions still require additional code savings.

The released assets are 64,000 bytes (day) and 60,416 bytes (night), saving
60,928 bytes / 59.5 KiB over the prior flattened-row scenes. Measured publication
rates are 9.98 fps for both variants. Both complete loops, all individual character poses,
160 reference frames, 768 linked row cases and 1,096 IRQ injections pass. Fight
handoff into Honda 2 advances 120 ticks in 120 fields; the regular fight/crowd
regression advances 360 ticks in 360 fields and retains a 163-byte stack margin.

The exact published cartridge SHA-256 is
`ba8707d4765d334c8297a6372aa801d9db6f1e45b30f618b3c581cc499298924`.
