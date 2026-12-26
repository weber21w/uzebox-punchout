# v110: Little Mac and Glass Joe animation demo

`default/PunchOutDemo.uze` is a runnable ATmega644 Uzebox demo.
It loops idle poses and left/right punches using the original ROM graphics.
Start pauses/resumes; Select returns to the first pose and preserves pause.
CUzeBox maps these to Enter and Space respectively.

This is a scripted visual milestone, not a playable match. There is no combat
logic, opponent AI, sound, dynamic HUD, or connection to the gameplay scaffold.
The twelve timed steps contain seven distinct composite images. Pose timing
and Joe's placement are authored for this demo, not a full NES frame replay.

## Build

Use the standard Uzebox build directory:

```sh
cd default
make
make size
```

`make` builds the ELF, HEX, EEPROM image, assembly listing, and UZE cartridge,
and prints AVR flash/RAM usage automatically. `make size` prints the size alone;
`make clean` removes compiled outputs while retaining the generated graphics.
Kernel and source include dependencies are tracked for incremental builds.

The Makefile uses AVR tools on PATH and `python3` on Unix. On Windows it detects
the locally installed Arduino AVR GCC 7.3 and bundled Python; it falls back to
PATH tools if those installations are absent. Override `AVR_BIN`, `PYTHON`, or
`ROM` on the make command line as needed (use forward slashes for Windows paths).
Python requires Pillow. The ROM must be the supported
Mike Tyson's Punch-Out!! USA Rev-A revision. Graphics are generated locally.

Compiled outputs live in `default/`. Generated graphics, the animated reference
GIF, pose sheet, and extraction metadata remain under `build/animation-demo/`.
Load the `.uze` in an Uzebox emulator or through the Uzebox bootloader.

The earlier PowerShell `tools/build_demo.ps1` remains available for compatibility;
that route still places compiled outputs under `build/animation-demo/`.

## Rendering

Stock video Mode 1 uses a 30 x 28 array of 16-bit flash tile pointers.
The converter precomposes both fighters and deduplicates 266 eight-pixel tiles.
Each animation step changes 69 tile pointers during vertical blanking. The
generated frames are independently addressable, so restart and repeated poses
cannot leave stale tiles behind. No external SPI RAM is needed for this loop.

Little Mac is originally a **background layer**. Bank 11 routines `$8280` and
`$8020` resolve and write his pose, using PPU increment 32 and the pose-selected
high/FE CHR bank. Joe uses the original `$C890` OAM expander, MMC2 latch handling,
NES first-eight selection, transparency, and priority. This demo does not replace
the custom SPI renderer being developed for the complete animation corpus.

The local kernel's inline mixer provides the verified sync timing even though
the demo does not play audio. Its null mixer was not used for the final build.

## Validation

- AVR GCC build: **27,596 bytes flash**, **1,877 bytes static RAM**, ATmega644.
  Runtime stack has the remaining 2,219 bytes; this is not a measured stack peak.
- All generated tile maps reconstruct their source DAC pixels exactly.
- CUzeBox development emulator: every sampled VRAM byte matches a complete
  expected frame; all seven unique composites were observed across a loop.
- Emulated Start pause/resume and Select restart pass, including restart while paused.
- 216 active scanlines measured exactly **1,820 clocks**, with no overrun.
- Existing SPI assets: six opponents, 228 states, 51,072 scanlines, and 1,377
  specialized span shapes still pass their file/model checks.
- Physical hardware has not been tested.

The repeatable emulator test is `tools/test_animation_demo_emulator.py --port PORT`.
Use a dedicated running CUzeBox instance with its localhost API enabled; this
test loads the demo and leaves the instance paused. It writes
`build/animation-demo/emulator-validation.json`.

The tested CUzeBox screenshot exporter saves a 640 x 480 backing buffer while
its frame renderer fills only the upper 280 rows. Unused lower rows may contain
artifacts in raw screenshot files. The reference GIF shows the intended 240 x
224 image; the emulator VRAM and scanline checks independently verify playback.

## DAC correction

Hardware output exposed a previously reversed DAC layout in the palette helper.
Uzebox PORTC expects **BBGGGRRR**, not RRRGGGBB. The shared converter now produces
the correct layout. All six existing local SPI asset folders were upgraded and
revalidated. `tools/upgrade_spi_dac_layout.py` performs the checked, idempotent
upgrade for older local v109 assets without retracing their geometry; fresh
builds already use the corrected mapping.
