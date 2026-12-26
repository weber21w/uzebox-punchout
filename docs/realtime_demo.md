# Real-time SPI opponent gallery

Build with `make -C default`. The demo is `default/PUNCHOUT.UZE`.
Copy that single file to the SD root and keep its exact filename. It includes
all fourteen opponents' resources; no separate DAT files are needed.
The hardware still needs 128 KiB SPI RAM, and the UZE must remain on SD.
Start pauses/resumes; Select returns to Glass Joe. Each matchup runs for six
seconds before loading the next. The display is blank during loading.

## Graphics and motion

The picture contains 240 original NES pixels (source X=8..247), including
the side ropes and corners. It is 232 lines tall, with eight extra floor
lines below the original 224-line source. Each match uses its original
background palette: blue, green, teal or light green floors. Shared tiles
avoid storing a complete duplicate background for every match.

The demo cycles through all currently extracted unique poses, not the
original game's ordered moves and durations. This is an animation and
renderer test, not a playable or gameplay-accurate port.

Enemies bounce horizontally and vertically. Their vertical range uses the
full safe floor area, Y=81..231, with bounds based on the union of their poses.
There is no artificial 24-pixel cap on shorter enemies. Pose changes can make
the visible head or feet sit inside those union bounds. Drawing an enemy up
to life-bar height is still unfinished: the upper 80 lines currently display
only background graphics.

Mac moves X=-40..67 and Y=-55..16 relative to his source position: 107 pixels
of horizontal travel and 71 vertically. These limits keep his 24-pixel row
blitters in the renderer's cleared area and his full poses on screen. Mac
remains in front of the enemy wherever they overlap.

## Implementation

Upper background tiles share graphics and maps across palettes. Below Y=80,
two 224-byte RAM buffers alternate, with eight additional flash pixels on
each side. SPI supplies 56- or 64-byte enemy rows; generated transparent Mac
blitters preserve pixels underneath him. Pixel timing alternates five and
six AVR clocks, giving 1,320 picture clocks and 1,820 clocks per scanline.
The four-channel audio mixer remains in the timing path; this demo is silent.

All current-opponent data is resident in SPI RAM during animation. There are
no SD reads between opponent transitions. Peak SPI use is 130,048 bytes.
The normal Makefile build uses 59,812 flash bytes and 3,139 static SRAM bytes.
The standalone Atmel build uses 59,798 flash bytes.
The distributable UZE is 1,352,192 bytes. Its standard header and CRC describe
only the AVR program; after the padded 60 KiB program region, sector 121
contains the PRB1 resource directory and sector 122 starts the resources.

## Verification

`tools/test_realtime_bundle.py` checks package layout, CRC and every resource.
`tools/test_realtime_demo.py` compares packed rows and runtime compositing
against source graphics, checks all opponents and poses, pause/resume,
loading behavior and scanline timing. `tools/test_realtime_cadence.py` runs
immediately afterward and checks 300 updates in 300 video frames for each
opponent. `tools/test_realtime_width.py` checks actual video-port pixels,
original side graphics and top/body alignment. Results are stored in
`default/realtime/validation.json`.

The runtime checks require an isolated CUzeBox API on localhost:19001.
`PO_TEST_ROM` can point the integration test to a folder containing only
PUNCHOUT.UZE. These are emulator tests; physical hardware is not yet tested.

