# Direct compressed-pair raster, v141

The previous goal turn made progress by verifying a lossless row packet and
rejecting full-row expansion in the remaining scanline window. This checkpoint
implements direct assembly output from sparse pairs: there is no intermediate
120-byte expanded row. It remains an experimental component, not a selected
video mode or a new playable UZE.

## Actual renderer

`tools/generate_native_mask_raster_v141.py` generates
`src/NativeMaskRaster.s`. A fifteen-byte bitmap selects nonzero pair literals.
Literal pairs have uniform low-nibble-first order; the generator's `literals`
helper converts v139's alternating order. Every semantic color remains opaque,
including DAC zero. Missing pairs use semantic color zero, the normal/tired
blue/blue identity. No color identities are merged or requantized.

The renderer uses one 256-byte palette page. X reads literals; Y indexes the
palette, with SWAP YL selecting the second pixel. This leaves Z available for
SPI receive and computed control flow. Fifteen bitmap bytes are copied in
reverse onto the owned hardware stack, then consumed with POP. Tail entry is
required: a CALL after copying the masks would put a return address above them.
Interrupts remain disabled. r1 is temporary during MUL and is cleared on return.

Sixteen fixed schedules handle each four-pair mask. Low-nibble, high-nibble and
final-high families occupy three banks of sixteen 128-byte slots. All data
shapes, including 120 nonzero pairs, are renderable; there is no sparse-row
admission rule. Bank alignment is 2,048 bytes. The banks occupy 6,144 bytes and
control/exit code another 32 bytes. An early draft unnecessarily padded the
control code to another alignment boundary; splitting its section removes
2,016 bytes of padding. The standalone test ELF includes a 68-byte harness.

The custom register/ownership contract is in `src/NativeMaskRaster.h`. It has
no fixed SRAM anchors, static allocation, EEPROM access or full-row output
stores. Each active call consumes fifteen mask-stack bytes and advances the
literal pointer by bitmap popcount. The fixture's peak stack is seventeen
bytes, including its two-byte caller frame; a relaxed tail-call fixture uses
fifteen. A production caller/IRQ context requires its own stack accounting.

Linked execution produces 240 pixels six clocks apart. Relative to active
entry, pixel callbacks occur at 18+6*x, black at 1,453 and return at 1,463.
The first twelve clocks dispatch the initial mask. The new routine has not yet
been integrated with HSYNC/audio or calibrated against field entry; the earlier
v139 line-wrapper proof does not automatically apply to this routine.

## Timed SPI and coverage

Each mask schedule opportunistically receives SPI bytes in otherwise free
cycles. Launch/read slots are selected to respect the existing completed
16-clock transfer model across every handler transition. The final reply is
read after black, leaving no pending transfer. Chip select remains caller-owned.
The receive buffer must hold 76 bytes and the selected stream must supply that
maximum; actual acquisition varies from two to seventy-six bytes with row shape.
Physical SPI/IRQ timing is still unverified.

`tools/test_native_mask_raster_v141.py` passes 5,876 cases per compiler, 11,752
combined, using seed `0x46914101`. It checks every pair code at every position,
every bitmap byte in each of fifteen positions, all literal counts including
dense rows, SRAM/palette/SPI address boundaries, 1,372 historical normal/tired
samples, 28 minimum-acquisition samples, and 256 relocated cases in the actual
ordinary LTO/GC/relax public-core link. Exact pixels/timestamps, custom ABI,
r1/SP, source/palette immutability, all RAM/I/O reads and writes and whole-memory
guards are checked. The relocated binary is executed because its bank-address
immediates legitimately differ from the standalone image.

`tools/probe_native_mask_supply_v141.py` evaluates every one of the 197,130
historical aligned paired rows against the same generated schedules. Acquisition
is 53..76 bytes: profile 1 reaches 53, all other profiles have a minimum of 55.
Thus each historical current row can acquire the maximum 53-byte historical
next packet. This is a historical transport fixture, not full current-game
graphics coverage or a new original-ROM run. Its digest is
`fc048b954d280c1fd38ddf4adfd2d5df98fb3f56f4281bfd9b5d0c39c3b8d7c5`.

The sparsity count alone is not a universal guarantee. The aggregate audit also
executes a deliberately dispersed 38-literal row on both linked AVR binaries.
It renders correctly but acquires only 48 bytes. Consequently neither this
historical bound nor a 38-literal limit may silently restrict full game content.
Dense current rows also render correctly while acquiring fewer next bytes.

## Integration still required

This removes the expensive full-row expansion step and halves the palette
storage. It does not yet implement a continuous FIFO or capped read protocol,
row-address/buffer publication, or a live AVR packet producer. Current masks and
literals still originate in the host fixture. Acquiring enough bytes numerically
does not prove that the next row can actually be presented under real HSYNC,
audio, SPI command, stack and field timing. Padding/overread and ownership must
be resolved explicitly, without truncating or omitting content.

The ordinary public-core-plus-component links still omit complete graphics,
producer, kernel/audio, HUD, crowd, menu and assets. No whole-application flash,
SRAM, stack or 131,072-byte SPI allocation is claimed. Full current graphics,
physical video/IRQ, original-ROM field-469 entry, perfect full Mac mechanics and
whole-bout pacing remain open. Production `PO_NATIVE_VIDEO` stays zero and the
existing single padded `dist/128k/PUNCHOUT.UZE` stays unchanged. No release is
shipped by this checkpoint; the full goal remains active.

## Reproduction

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tools/generate_native_mask_raster_v141.py
PYTHONDONTWRITEBYTECODE=1 python3 tools/probe_native_mask_supply_v141.py
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_mask_raster_v141.py --compiler avr
AVR_BIN=/home/datastream/toolchains/avr-gcc-16.1.0-x64-linux/bin PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_mask_raster_v141.py --compiler gcc16
PYTHONDONTWRITEBYTECODE=1 python3 tools/audit_native_mask_raster_v141.py
```

The aggregate is `build/native-mask-raster-verification-v141.json`. Earlier
audited sources/results are retained unchanged. Draft assembly initially used
unsupported negation outside hi8; the final code uses PM_HI8 negative relocations
on aligned banks. Draft joint tests also assumed a caller frame that normal
linker relaxation removes; tests now derive and verify the actual 15/17-byte
stack. The first 5,848-case suites passed, then final suites reran after the
padding reduction and addition of worst-acquisition rows. No process was
restarted merely because an observation timed out.
