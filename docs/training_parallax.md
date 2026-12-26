# Training scene parallax

The compact replacement is documented in [training_runtime.md](training_runtime.md).
The sections below describe the earlier flattened-row adaptation and the analysis
that led to the runtime compositor.

## Visual correction and SFA2 review

The published PRL1 adaptation below has visual errors reported by the user:
its leftward scenery motion implies travel opposite to Doc and Mac's facing,
the skyline foundation is split between scroll bands, and the pavement is
stationary. Pixel-exact patch replay validated the compiler/player agreement;
it did not validate the chosen motion against the NES. These are separate checks.

The corrected layered reference is in `default/training-layers-analysis/`.
`capture_training_layers.py` extracts a clean background and the original OAM
opacity mask, rather than trying to recover transparency from flattened RGB
frames. `screen_capture.render(capture_mask=True)` returns that optional mask;
ordinary exporters keep the existing return value. The reference moves scenery
right to imply leftward travel, keeps the upper band's foundation through
cropped row 125, and scrolls the lower scenery and pavement behind the original
opaque character pixels. The 3/6-pixel sampled rates remain an approximation;
the exact NES scroll update cadence has not been verified.

SFA2's `fifo_display/main.c` provides the applicable architecture:

- `RowCamera` selects a horizontal offset per line from `scroll_rates`.
- `Span` restores clean SPI background pixels and calls `AudioBlit` for
  transparent actor spans before writing to the back buffer.
- `Row` limits restoration to old/new actor damage and changed scroll regions.
- `ScanRows` supplies each line's bank/address; `Present` publishes a completed
  back buffer while the front buffer remains stable.

`fifo_display/compositor.s` supplies its linked assembly implementation.
The technique transfers, but its packed pixel format, wider world canvas,
buffers, palette handling and SPI/video schedule must be adapted. PunchOut's
current presentation renderer uses RGB triplet indices and one sequential
read through all scene lines; it cannot obtain arbitrary per-row scroll offsets
just by changing a C variable. This is not a drop-in kernel replacement.

The corrected daytime patch experiment needs 181,039 bytes before sector
padding, including 61,681 source bytes and 92,478 command bytes. It exceeds both
the 128-KiB scene budget and the existing 16-bit source/stream-start format.
Duplicating more composed frames is therefore not the preferred integration.
A runtime background/transparent-actor path with selective row offsets is the
next implementation step. Its final flash, SRAM and SPI budget remains open;
there are only 488 flash bytes free in the current playable build.

`python -B tools/analyze_training_layers.py` generates corrected day/night GIFs,
compares every opaque and background pixel to its independent layer source,
checks foreground motion and exact loop reset, and records the patch cost.
This analysis does not change the playable cartridge. The previous PRL1 build
described below remains the published implementation until the runtime work is
complete.

## Published PRL1 implementation

The daytime and nighttime Doc-on-bike / Mac-jogging scenes now combine their
existing original-ROM character animations with two simple scrolling layers.
The skyline advances three pixels every six video fields; the water and fence
advance six pixels at the same cadence. Characters and pavement remain fixed
in screen position. This is an adaptation of the scenery motion, rather than
a reproduction of the NES's complete training-script choreography.

Playback uses the existing PSC2 resident patch player. Distinct scenery rows
are stored twice, allowing any circular triplet-aligned shift to refer to one
immutable 80-byte strip. Character patches retain the original art and timing.
The loop runs 484 fields, including a four-field hold after the scenery wraps.
Each scene has 135 patch events and occupies 92,672 bytes of SPI RAM while it
is displayed, then is replaced when the next scene loads. Music is preserved.

There is no added program flash or permanent SRAM. The two resources add
109,568 bytes to the SD cartridge payload. The playable program remains at
60,952 flash bytes, with 488 bytes free. Training fits within 128 KiB by itself;
the current full playable release still requires 256 KiB for fight rendering.

`tools/training_parallax.py` contains the asset transformation. Both the full
scene exporter and incremental crowd builder apply it, so future rebuilds keep
the effect. `tools/build_training_parallax.py` stages a cartridge in
`default/training-playable/` without recompiling or changing any gameplay code;
`--publish` updates the crowd cartridge and `default/PUNCHOUT.UZE`, retaining
the prior release assets in `default/training-before/`.

Host replay verifies every generated frame and the exact loop reset. The live
test checks both scene variants, character and scenery changes, zero SD reads
during playback, 1,820-cycle visible scanlines, and Start-to-next-matchup routing.
Its simulated Start press is held 24 fields to span multi-field patch playback.
The existing player handles patch lists synchronously, so this implementation
does not guarantee capture of very short controller taps during a large update.

Both live variants passed, including their next matchup transitions. Independent
host checks verified all 270 generated event frames, original character pixels
and timing, music bytes, code identity, cartridge CRC, and all 112 other resource
slots. The published cartridge SHA-256 is
`7eed52261d42ade5889f754eb58c2af750374fb6d39a908053a7b561f2c2b660`.

```text
python -B tools/build_training_parallax.py
python -B tools/test_training_parallax.py
PUNCHOUT_PROBE_DIR=default/training-playable python -B tools/test_training_scenes.py --emulator
python -B tools/build_training_parallax.py --publish
```

The emulator command requires the dedicated PunchOut instance on port 19001;
other project emulators must remain untouched. Live results are saved in
`default/training-playable/training-emulator-validation.json`.
