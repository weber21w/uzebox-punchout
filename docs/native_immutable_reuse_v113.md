# Immutable field reuse, v113

This prototype restores exact-input and conservative dirty-command reuse for
the PN54/IR54/NR54 backend. It does not advance or skip game updates. The goal
remains active and incomplete; this is not a new playable release.

The current images have a 1,664-byte field-cache region, not a separate RM01
row-memo allocation. The earlier handoff's suggestion that both arenas were
reserved was incorrect. The new allocator changes that existing cache to
IF01, with two 832-byte slots, and allocates no additional SPI RAM. All 14
131,072-byte images still fit, with a minimum of 2,617 free bytes. Every byte
outside the cache and its 24-byte directory is unchanged from v110.

Each slot stores its ready byte, 32-byte configuration, 256-byte OAM, 211-byte
RAM shadow, field result/checksums, and 30-byte mapper latch. Exact reuse
requires full input comparisons, an intact snapshot, the same immutable
catalog and caller generation, and current epoch/owner/window admission.
The generated flash table binds each profile to its canonical cache address;
a CRC-correct directory cannot redirect writes into pixels or commands.
All command writers must participate in invalidation or reinitialize the
cache. The standalone full producer is an oracle/internal fallback, not a
second independently permitted writer while the cache is live.

Changed inputs first invalidate the selected slot. The existing ASM OAM,
shadow, viewport and mapper-mask helpers conservatively mark affected rows.
At most 64 dirty rows use the new private foreground patch and Visit loop;
larger changes currently fall back to a full preparation. The foreground
table is never marked wholly valid by a partial fill. The Visit loop skips
clean rows, invalidates class reuse across gaps, and validates the first
processed row even when it starts inside an eight-row band. The old public
row-entry paths are not part of this private component.

Each dirty row updates three source-opcode bytes and six actor bytes. Row 0's
opcode belongs in temporal seed record 151; every subsequent row's opcode
belongs in its preceding record. Trim bytes, blank terminal records, source
pixels and old-front commands remain unchanged. A ready byte commits last;
an interrupted late commit forces a cold recovery before subsequent reuse.
Publication remains a separate actual CLI-protected operation.

The live tests execute 8 base fields with GCC7 and 16 with GCC16, covering
Joe and Sandman, both buffers and erase policies, and both tired settings
with GCC16. Their complete foreground, semantic rows and commands match the
existing original-C fixtures. Additional native-capture transitions are
compared against executed full preparations: 84 reuse preparations with
GCC7 and 168 with GCC16. These include 24-, 32- and 64-row updates, a first
dirty row at Y115, an edge update beginning at Y83, exact hits, full fallbacks,
and recovery after the final ready-byte interruption. These are two-profile
live tests, not a complete 14-profile gameplay or whole-bout proof.

Separate real-AVR protocol tests run 915 cases per compiler across all 14
layouts, including 256 deterministic changed-input cases, namespace changes,
directory and snapshot corruption, interrupted reads, latch updates and
wrong phases. Both compilers produce the same result digest. Separate
alternation tests actually publish one cold opposite buffer and then three
exact hits through the shared cache state. Publisher tests retain all 174
accepted/rejected and incoming-IRQ cases per compiler. No preempting physical
raster IRQ is executed here.

GCC16 measured preparation costs are:

| Path | Clocks | SPI command writes |
| --- | ---: | ---: |
| Exact inputs | 41,547–41,555 | 0 |
| Sandman 32-row updates | 216,226–219,501 | 288 |
| Sandman 24-row update | 236,733–236,736 | 216 |
| Sandman 64-row update | 391,996–391,999 | 576 |
| Full fallback after changed inputs | 593,624–627,074 | 1,520 |

A changed preparation also writes 539 bytes of private cache state, including
invalidation. The optimistic preparation window is 124,439.67 clocks. Only
exact hits meet it in this tested set; partial and broad changes still miss
the deadline. The cache adds overhead to broad changes. There is no claim of
full-speed whole-bout pacing.

The component links use 62,072 flash bytes with GCC7 and 61,148 with GCC16.
All eight calibrated graphics sections remain byte/address exact. Cache
protocol code occupies a previously free tail gap at 0xF100. The stream grows
28 to 31 bytes, the new caller-owned cache state is 34 bytes, and measured
component .data is 58 bytes rather than v112's 26. Maximum tested live stack
is 270/315 bytes. These are component figures, not complete game/audio/IRQ
flash or SRAM fit. The new coordinators, snapshot protocol and patch emitter
are still provisional C; not all critical code is assembly.

No fresh original-ROM execution, physical field-469 handoff, live HUD/crowd
or new raster replay is proved here. Production PO_NATIVE_VIDEO remains 0.
The release SHA-256 remains
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final delivery still requires one padded PUNCHOUT.UZE with packrom dependency=
embedded assets, no EEPROM and no runtime sidecars.

Next work must reduce actual changed-frame costs, particularly full fallback
and per-group foreground/actor/command coordination. Identical-input speed
must not be substituted for whole-bout timing. Preserve this C prototype as
the comparison target when replacing critical coordination with assembly.
