# Native row commands

`PunchOutNativeRowCommand.{c,h}` converts a decoded predictive row to the
native raster ABI. This is a frontend component, not a playable cartridge.
It supplies no static SRAM, SPI writes, dirty-row ownership, erase cursor,
OAM generation, viewport split selection or front-buffer publication.

Each semantic row has nine bytes:

| Bytes | Contents |
| --- | --- |
| 0..2 | OP: physical address low/high, then X/bank flags |
| 3..5 | A: drawing word-address low/high, then X |
| 6..8 | B: drawing word-address low/high, then X |

OP flag bit 7 is physical SPI bank 1; the remaining seven bits are X minus 24.
Every 22-byte physical row must fit within one bank, and its X must be 24..151.
The caller provides a live opponent OP record when the predictive program has
no SPI override. A decoded override selects its exact normal or tired address.

For each active drawing, canonical X is `(origin*8 + relativeX) & 255`.
Camera displacement, `176-scroll`, is added **after** that wrap. SPI applies
the displacement only when its decoded `PO_ROW_SCROLL` flag is set. Reversing
these operations can wrap a negative live position into an unrelated location.
Unrepresentable positions fail without changing the destination. No approximate
clipping or pose fallback is used. Upstream must still prove that the actual
drawing stores fit the visible raster row.

The origin comes from the semantic key: Mac's origin when Mac is present,
otherwise the referee's origin. The caller must use the original sprite-zero
split's viewport. Inactive drawing slots use the calibrated blank entry and
X=88. Active A/B PCs retain their 14/15-bit predictor limits. Invalid flag
combinations, pointers, blank entries and physical record boundaries reject.

`Build` produces a semantic row. `Record` then creates the raster's pipeline
record: **OP(current), A(previous), B(previous)**. Inputs may alias the output;
it reads the required bytes before committing a complete result. Neither
function changes the visible front pointer.

The skew function explicitly reads nine source bytes into scalar temporaries
before writing output. This preserves aliasing and removes the intermediate
AVR stack buffer: GCC 16.1 measurements fell from 187 to 70 clocks and from 11
to 3 stack bytes. The standalone GCC 16.1 routine also shrank from 140 to 76
bytes. This is a local command-building improvement, not a whole-field pacing
result.

`tools/test_native_row_command_avr.py` independently derives expected command
bytes from all 1648 unique allocated payloads (12373 decoded semantic rows),
with both normal/tired addresses and varied origins/scrolls. It also exercises
malformed flags, coordinate and bank boundaries, atomic output rejection and
the skew with output aliasing either input. Both AVR compilers execute the
public Build API as well as the wire-fixture wrapper, with a physical stack
and callee-saved register checks. No static SRAM is added.

`tools/test_native_mac_video.py --row-commands <tested-command-folder>` executes
those AVR C functions to generate every command before the complete raster.
It compares each record byte with the independent existing command oracle and
then checks the resulting body pixels and video/sync/audio events. The selected
five fields are Joe updates 43/92 and Kaiser updates 303/305/375. They use PN45
allocated images and normal Mac colors. Key/foreground selection still runs
on the host, erase uses the pixel oracle, and the upper HUD/crowd is constant.
These tests do not establish live field-469 handoff or whole-bout pacing.

The full GCC 16.1 diagnostic link, including command building and the retained
legacy frontend, is 69406 bytes against the 61440-byte limit. It leaves 297
bytes of stack address space; a real main plus IRQ watermark remains required.
Drawing word addresses in allocated NR45 metadata still bind the v42 ELF and
must be regenerated after the final target is relinked.

Reproduce the component test:

```sh
python3 tools/test_native_row_command_avr.py --packed build/native-row-linear-v45 --lto --output build/native-row-command-avr-v46
AVR_BIN=/home/datastream/toolchains/avr-gcc-16.1.0-x64-linux/bin python3 tools/test_native_row_command_avr.py --packed build/native-row-linear-v45 --lto --output build/native-row-command-gcc16-v46
```

These outputs are intermediate test fixtures. Final deployment remains one
padded `PUNCHOUT.UZE` with its concatenated dependency payload embedded.
