# Joined compact fight plans and command consumption (v88)

`NativeFightPlan.c/.h` joins the v87 immutable row traversal to the real SC57
source cache and command builder. It is production preparation code, with a
13-byte caller-owned plan and no new static buffer or SPI allocation. The full
native frontend and physical admission/deadline remain absent; production still
selects `PO_NATIVE_VIDEO=0`.

Init validates the initialized command/cache/record objects and foreground
Ready descriptor against the resident SC57 directory. Stage reads actual
three-byte foreground rows, composes all144 rows through the existing assembly
coordinator, and writes nine-byte plans at offset224 in the selected inactive
1520-byte command buffer. Writes are batched through the command builder's
existing10..250-byte buffer, using its largest multiple of9. Partial staging
is private and never authorizes publication.

Consume invalidates that staged plan before beginning command generation.
SourceCache_Begin now reuses the same448-byte arena as its hash. Each compact
row is read into a local before the assembly Push emits its previous command.
Finish appends terminal rows and the seed, resolves source misses, and commits
cache tags. The caller receives field metadata only after the final admission
check. Consume does not call Publish or advance gameplay, clocks or inputs.

Stage also clears the row reader's metadata-cache-valid tag before hash reuse.
The hash overwrites its sixteen cached bytes at work432..447; an unchanged
epoch must not make a subsequent preparation trust that old tag. The actual
same-epoch second-field tests exercise this lifetime transition.

## Integration error found and corrected

The v87 experimental staging callback was supplied an FG62 table from the
older scalar reference without applying the later stable-color and source-ID
collection mappings. Its C/assembly coordinator comparisons were exact for
those supplied inputs, but some resulting fallback IDs were outside the
resident PN52 namespace. They were not valid command-consumer fixtures.

The joined run caught this on Sandman's Y93: the old staged ID1809 exceeded
the current1135 resident sources. The current foreground resolver selects
compact ID810 for that row. v88 obtains the foreground table from the actual
resident FG64 reference resolver and independently checks every entry against
the legacy scalar table followed by both explicit mappings. A new host row
oracle then composes semantic expectations with those correct inputs. v87
staged wire files are not reused as expected output. Stage additionally rejects
every selected source ID outside the resident record count before staging it.

This supersedes the v87 experiment as evidence for *resident* semantic source
IDs. Its input/ABI/alias/interruption comparisons remain bounded component
checks; neither checkpoint establishes a complete frontend or release. No
asset/data bytes, drawing fonts, gameplay rules or ROM movement changed here.

## Final verification

Both GCC7.3 and GCC16.1 execute the actual AVR instructions, kernel SPI reads
and writes, assembly row coordinator, assembly Push and source-cache probe,
with no function-call hooks. For every field, the staged nine-byte rows match
the corrected host producer. The entire resulting SPI image, including all
1520 command bytes, source pixels, tags and dirty marker, matches a separate
run that feeds the canonical eleven-byte rows directly to the C Push reference
and then Finish. This executes the in-place9-to10-byte overlap schedule, rather
than relying only on address arithmetic. Both command buffers and narrow/wide
clear policies are exercised. Source/OAM and SPI outside staging remain intact
during Stage.

- All14 opponents, normal/tired colors, cold and same-epoch warm preparation:
  56 fields and8064 row plans per compiler.
- Four distinct referee display/color pairs selected from the six prior clip
  fixtures, cold and warm:8 fields and1152 row plans per compiler.
- Every valid batch capacity10,20,...,250, with exact-capacity tail canaries:
  50 further Sandman fields and7200 row plans per compiler.
- Each roster/referee/capacity suite checks14 failures: epoch/close during
  staging reads/writes and consume reads/writes, a nonresident source ID,
  and five atomic Init rejections. Total378 per compiler across these suites.

Thus114 field executions and16416 row plans per compiler have complete
command/cache equality with the direct C reference. The capacity suite repeats
the Sandman input across25 configurations; these are not114 unique game fields
or full bouts. New executed-ROM gameplay updates and full raster pixel draws
are not added by this checkpoint. The earlier v86 ROM movement/recovery proof
remains current through the bound checkpoint chain.

The foreground table is still supplied by the host FG64 oracle as a controlled
fixture. Native foreground Fill and its timing have not yet been joined. There
is no active raster, field clock, nested IRQ or live Working/Present frontend in
these tests. Exclusive inactive-buffer ownership and a sufficient preparation
window remain prerequisites, not conclusions of the transfer-failure checks.

## Timing and fit remain open

| Sandman, capacity90, clocks | GCC7.3 cold | GCC7.3 warm | GCC16.1 cold | GCC16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| Mapper Begin | 40341 | 40341 | 40341 | 40341 |
| Stage | 469167 | 469186 | 449553 | 449572 |
| Consume/Finish | 711337 | 205095 | 668088 | 197720 |
| Total | 1220845 | 714622 | 1157982 | 687633 |

The slowest selected cold referee total is1837064/1873986 clocks. These totals
exclude foreground construction, game core, IRQ work and publication; they
remain far above the optimistic124440-clock preparation allowance. The wider
integration measures additional real work and correct IDs, so it is not an
overall speedup claim over v87's smaller staging experiment. The plan loop and
cache/metadata paths still include substantial C; all-critical-assembly is
incomplete. Further exact reuse, batching and assembly optimization are needed.

Observed stack is187/192 bytes for roster and all batch sizes,264/280 for the
selected referee fields. Caller-owned row/cache/command/plan/foreground state,
batch and OAM are separate from that stack. No whole-game concurrent stack or
SRAM fit is implied. The component has56436/56566 loaded section bytes, including
the existing native fonts/maps and the C-reference test function, with extent
60942. To test both implementations, the578/504-byte C Push reference occupies
a fixed unused font gap at0xB980. Production Push remains assembly. The old
solo/edge/referee fonts, maps and bridges are byte-for-byte unchanged. This
test link excludes the complete game core, original font, frontend/audio/full
ISR and does not prove final target fit. No EEPROM code/data is linked.

All14 allocated SPI images remain131072 bytes, minimum20791 free, Sandman30758.
The release `dist/128k/PUNCHOUT.UZE` is unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The eventual release remains one padded `.uze` with packrom `dependency=`
embedded assets, no EEPROM and no runtime SD sidecars. Goal ACTIVE / INCOMPLETE.

Next work is native foreground Fill/Ready integration, profiling and reducing
complete cold/warm preparation, then real Working/Present/fullISR/admission and
combined flash/SRAM/font fit. Physical field469, original rendered output,
live HUD/crowd, full game-state coverage and normal/SLOW whole-bout pacing all
remain required before shipping.
