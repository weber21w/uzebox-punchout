# PunchOut's local kernel

The playable builders use this directory, copied from `../../../kernel` on
2026-10-28. `upstream-sha256.json` records the original file hashes. Copyright
and GPL license notices remain in the copied sources. Changes here affect
PunchOut only; the historical gallery/prototype targets still use the shared
kernel and its stock video modes.

This is the dependency subset for the custom playable video mode and Zelda3
2A03 mixer. It includes the optional legacy Bootlib source, but not stock video
modes, waveform tables, mouse support, or stock mixer implementations. The
playable build continues to select its custom mode/mixer from the generated
output directory. Generic unused C helpers are removed by section GC and LTO;
deleting their source would not itself save flash.

`controllers.s` replaces the C `ReadButtons`/`ReadControllers` path. It reads
the first eight serial bits on both ports once per VSync. The SNES layout is
B, Y, Select, Start, Up, Down, Left, Right. In `defines.h`, `BTN_A` aliases Y,
so B keeps its existing punch and Y supplies the former A punch. The four
SNES-only buttons beyond the first byte are ignored. `ReadJoypad` retains its
16-bit API but returns a zero high byte. The pad cache keeps its original
storage layout. B+Y+Select+Start resets, provided no D-pad direction is held.

Clock and latch delays retain the stock four-LPM waits. Interrupts stay enabled
for nested HSYNC service. The new reader does not attempt device detection:
the old test depends on shifting a complete SNES word, and the game never uses
connection status. A disconnected line remains pulled high and reads zero.

`tools/test_local_controllers.py` executes the linked AVR routine against a
serial pad model for all 65,536 input pairs, checks reset branches and pulse
timing, and exercises both `ReadJoypad` ports. The emulator companion checks
the actual serial input and translation into the NES gameplay input byte.
Run `make -C default playable-controller-test` against the local release;
the emulator companion requires the private emulator API at port 19001.
