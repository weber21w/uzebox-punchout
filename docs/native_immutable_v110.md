# PN54 immutable-source prototype (v110)

The active goal remains the complete, original-ROM-verified Mac movement port
on128KiB, with unchanged graphics, field469 and whole-bout pacing. This
checkpoint is a renderer data-flow prototype. It is not a playable release,
a new original-ROM execution campaign or a complete real-time proof.

All14 images now have permanent22-byte source records and independent
byte-aligned row operands with one-byte offsets. All17,539 source IDs keep
their original pixel bytes; every root, vector, exception and dictionary
pointer is rebound to the new metadata. The tightest131,072-byte image has
2,617 bytes free. The formats are explicitly versioned PN54/IR54/NR54;
old PN52/PT52 consumers reject these intermediate images.

`NativeImmutableSources.c` validates the pointer and descriptor CRC16s,
source coverage, bank containment, metadata signatures, canonical zero row
and disjoint source/metadata/directory/command/pose/foreground-index extents.
It also excludes reserved header, extra and crowd memory. Initialization is
atomic and read-only. The CRC32 fields identify offline-verified assets;
initialization does not recompute the complete asset CRC32s. State and image
must remain immutable after initialization. Pose addresses can occupy either
SPI bank, so the new source state retains the full32-bit address.

`NativeImmutableAddress.s` maps a semantic source ID to a complete row without
SPI access or stack workspace. All17,539 IDs and the final pixel bytes match
the previous catalog. Across both AVR compilers, the assembly lookup takes
101..145 clocks. Each compiler passed20,335 initialization/address tests,
including directory faults, physical SPI epoch/close events and state fuzz.

`NativeImmutableCommands.c`, its assembly Push/emitter and its actual AVR
publisher preserve the existing ten-byte temporal commands: source from the
next row, actors from the previous row, the hidden first-row seed, eight
terminal blank sources, full-row trim21 and the existing narrow/wide erase
policy. The builder checks current front ownership and admission before and
after command transfers. Only the back command buffer changes. There is no
runtime source expansion, tag write, eviction or deferred source patch.
The publisher commits the front pointer/trim/gap/owner with interrupts disabled
and closes preparation. The frontend still owns the admission/deadline proof.

Both GCC7 and GCC16 passed128 fields drawn from the verified original-C
semantic row fixtures: all14 catalogs, both Mac colors, both command buffers,
narrow/wide erase and four referee fixtures. Entire command bytes, public
state, batch bytes and SPI writes match the separate C implementation and
independent temporal command expectation. Twelve transfer failures each
reject publication and recover on a fresh admission; eight initial admission
cases check rejection before SPI. Another3,981 direct Push cases per compiler
cover every X/status/phase/row-count/owner byte plus deterministic row fuzz.
These tests supply the semantic row arrays. They do not execute the foreground
or metadata producer, nor the raster consuming the new command buffers.

Command preparation writes exactly1,520 SPI payload bytes and reads none.
Its measured assembly cost is104,151..107,043 clocks with GCC7 and
104,337..107,229 with GCC16, including the real kernel SPI, Begin,144 Push
calls, Finish and the producer loop. Source initialization and final
publication are outside that timing. No full application flash/SRAM fit is
claimed by these small linked component executables.

The new graph/decoder is also verified separately:339,928 host queries match
the unchanged original C, and36,913 actual AVR cases per compiler compare
C/assembly decoding, including all34,269 reachable selected programs and
SPI faults. The assembly selected decoder is currently slower than the C
reference (GCC16 averages1,601 vs1,525 clocks per selected program). Its burst
reader remains C. This is a correctness checkpoint, not a decoder speed win.

The existing isolated raster consumes352,833 clocks, leaving an optimistic
124,439.67 per nominal60Hz field at28,636,360Hz before game/outer-IRQ/other
integration. The command-only path leaves at most about17,210 clocks in the
worst measured case. Full production is therefore still unproved and requires
more data-flow/dispatch work; do not infer feasibility from this component
fitting alone. Do not add the decoder corpus average to an invented field
estimate: run the real producer and count its actual paths.

Next: move the432-byte foreground output into SRAM freed by the removed
448-byte source hash, adapt the checked FG64 producer and NR54 selector to the
immutable command API, then measure changing Sandman/referee/KO fields through
all stages. Reduce repeated metadata/vector reads and call/dispatch overhead
from that profile, preserving every original update and actor/source operand.
Then replay actual composited raster/HUD/crowd, integrate the game/IRQ/audio,
execute original-ROM movement fuzz and verify field469 and complete bouts.

Production remains PO_NATIVE_VIDEO=0 and the existing release remains unchanged.
Final deployment must still be one padded PUNCHOUT.UZE using packrom dependency=
with embedded data, no EEPROM and no runtime SD sidecars.
