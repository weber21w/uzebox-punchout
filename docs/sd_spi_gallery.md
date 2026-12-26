# Previous bitmap gallery (PUNCHOUT-GALLERY.UZE)

Build with `make -C default gallery`. The target is
`default/PUNCHOUT-GALLERY.UZE`; `make -C default gallery-size` reports AVR usage.
The primary `PUNCHOUT.UZE` now contains the [real-time gallery](realtime_demo.md).
The previous flash-only demo remains available as `make -C default mac-demo`.

Copy `PUNCHOUT-GALLERY.UZE` and all fourteen `PO00.DAT` through `PO13.DAT` files from
`default/` to the SD card root;
older POA1/POR1/POR2 data files are incompatible. In CUzeBox keep the data beside the UZE.
The UZE declares exactly 128 KiB SPI RAM and has zero JAMMA flags: standard
orientation, without rotation or flips.

Each opponent's entire extracted animation set loads once from SD into SPI
RAM. The ring stays visible and Little Mac cycles through idle and punch poses
while the opponent plays its ordered moves. After the last move the program
loads the next of fourteen matchup profiles, including rematches, then wraps
to Glass Joe. Loading briefly blanks the screen only BETWEEN opponents.
There are no partial-opponent batches or SD reads during an opponent's sequence.
Start pauses both fighters; Left/Right switches opponent; Select returns to Joe.
Switching or restarting preserves pause state.

## Position and movement demonstration

The enemy is now a transparent layer composited over the stationary ring, with
Mac drawn in front. Moving it restores the old position from the base ring;
background tiles no longer travel with the boxer. A repeating motion path runs
alongside the pose sequence: slide left/right, move vertically, launch upward
24 pixels, then fall with larger downward steps and settle at the starting point.
This is a movement capability test, not original knockout physics or KO poses.

Current positioning uses individual pixels in both axes, including negative
offsets. The demo includes one-pixel slides and diagonals, followed by a faster
launch/fall. Typical offsets are -8..+8 pixels
horizontally and -24..+16 vertically. The demo clamps the full union of each
opponent's poses to the SPI viewport, leaving side margins; large opponents
can have a narrower range. The static 24-pixel left column cannot contain an
animated boxer. There is no perspective scaling. An updated picture appears only when its hidden buffer is complete, so
movement depends on changed tile count and is not fast enough for gameplay.
A King Hippo sample of this single-pixel build completed 5 screen updates in
235 video frames: about 1.28 animation updates/second at 60 Hz video. This is
a positioning/asset correctness demo. A real-time fight needs the planned
scanline/span renderer, with its complete timing budget verified separately.
Mac keeps animating while each opponent moves; only opponent loads blank the
screen. No additional SD reads or copies of poses are needed to translate them.

## Storage and renderer

Stock Mode 748 row mode 4 displays 192 x 216 pixels. The leftmost 24 pixels
contain static ring graphics in ten deduplicated AVR tile rows; the remaining
168 x 216 pixels come from SPI. The source scene is cropped symmetrically to
192 pixels and both fighters are centered in that full width. Each opponent uses a shared 15-color opaque
palette plus transparent index zero; colors are approximated to Uzebox output.

Two 18,144-byte bitmap buffers begin at SPI addresses 0 and 18,432. Assets begin
at 36,864 (0x9000). Repeated 8 x 8 tiles are stored once; pose maps and ordered
sequence entries reuse those tiles. The largest complete scene is Mr. Sandman:
79,872 asset bytes plus the buffer region totals 116,736 bytes (114 KiB),
leaving 14,336 bytes in a 128 KiB chip. No larger SPI RAM is required.

Each destination tile samples up to four neighboring source tiles and combines
their transparent pixels at the requested offset. No extra shifted sprite copies
are stored. The AVR prepares changed tiles in the hidden buffer over several VBlanks and
then switches the display address. The previous complete picture stays visible
until the new picture is ready. Mac advances independently of opponent pose
holds. Animation speed depends on changed-tile work, so this is not NES-exact
timing. The VBlank work limit protects the SPI bus used by scanline rendering.

The POR3 files have a 512-byte header, then a 4bpp tile atlas, a 21 x 27 base
ring tilemap, rectangular transparent enemy pose maps, Mac overlay maps, and four-byte
sequence entries (16-bit pose index, duration, reserved zero). Header offsets:
4: file length; 8: 16-byte palette; 24/26/28: 16-bit sequence/pose/tile counts;
30: Mac pose count; 32/36: enemy/Mac tile rectangles (x,y,w,h); 40..59: five
32-bit offsets for atlas/base/enemy/Mac/sequence. Offset 96 contains the 32-bit
left-column data offset, byte 100 its unique row count, and bytes 101..127 its
27 row IDs. Each unique left-column row holds 96 packed bytes (24 x 8 pixels).
All integers are little-endian.
Files are padded to 512 bytes. Each entire file resides at SPI address 0x9000.

AVR usage: 14,794 bytes flash and 3,145 bytes linker-accounted static RAM.
Mode 748 additionally reserves 384 bytes at fixed addresses for its palette,
line buffer and render stack. The remaining AVR RAM is available for the main
stack. `default/resident/manifest.json` records per-opponent sizes and hashes.
`tools/build_resident_demo.py` packs the intermediate extracted POA1 assets
from `default/gallery/`; only the POR3 files are shipped beside PUNCHOUT.UZE.

## Extraction limits

The demo contains 1,884 ordered animation entries from the existing extraction,
with repeated poses preserved and a stable placement anchor per opponent.
It executes the original $C4E7 scheduler and $C890 sprite renderer against the
user's Rev-A ROM using a neutral combat baseline. Knockdown and other
combat-dependent branches remain incomplete. Soda Popinski and Super Macho Man
selectors $48/$50 are excluded because their uppercut transitions remain broken.
This loads all currently extracted poses per opponent, not every frame in the
original game. Gameplay, exact NES timing and palette animation remain separate
work. Source coverage and exclusions remain in `default/gallery/manifest.json`.

## Validation

`tools/test_resident_demo.py` connects to an isolated CUzeBox API on port 24689.
It verifies all fourteen complete resident files, reconstructs displayed scenes
from the packed file and compares full SPI framebuffers, checks that Mac and
enemy advance without SD reads or display disabling, exercises automatic
opponent advance and controls, and checks 216 scanlines at 1,820 cycles.
The left-column AVR pixels are also compared for all 27 rows of every opponent. Full translated framebuffers are compared at left, right,
launch, landing and restored positions, and all opponents must move in both axes.
Results are saved to `default/resident/emulator-validation.json`.
The current build passed all fourteen resident-file comparisons, full-buffer
comparisons at horizontal/vertical motion extremes, no within-opponent SD reads, automatic Joe-to-Kaiser
advance, pause/restart, and all 216 scanlines at 1,820 cycles with no overrun.
`tools/test_resident_assets.py` also validated all 1,884 sequence entries,
file bounds, tile references, matching deployment files, UZE CRC and zero JAMMA flags.
Physical Uzebox/SD/SPI hardware testing is still required.

The extraction's existing geometry regression covers all fifteen ROM profiles
(including attract mode). The reference test matched 109 captured FCEUX renders
for OAM, geometry and CHR selection; those cover only a subset of game states.

The generated PNGs show the full 192-pixel display. GIF previews show the first
20 sequence entries; the runtime still plays every packed entry.

`default/resident/movement.gif` is captured from the tested emulator framebuffers
and shows Joe moving, with the ring restored and Mac animating.
