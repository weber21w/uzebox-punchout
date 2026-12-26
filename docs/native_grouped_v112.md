# Grouped physical selection (v112)

The active goal remains the complete original-ROM-verified128KiB game with
unchanged graphics, field469 handoff and whole-bout pacing. This checkpoint
changes physical metadata selection to reuse complete fine-Y groups. It is a
component optimization, not a playable or full-speed release.

`NativeIndependentGroup.c` resolves class widths, root entries, relative
origins/clipping and ordered foreground exceptions once for all eight fine-Y
positions. Each applicable independent payload is fetched once and its
selected records decoded from private SRAM. Valid/empty masks and the first
matching exception for each fine position retain original precedence. Unknown
fine positions remain unknown. The extended-class admission checks are
unchanged. Larger bounded payloads retain scalar selected-record handling,
so inactive padded records do not broaden acceptance. Group failure leaves
the accepted-mask output unchanged; private program scratch may be partial.
The initial implementation is a portable specification, still C.

Across all14 catalogs,42,491 groups match339,928 unchanged original-C queries,
including all275,286 accepted16-byte programs and every unknown mask. Another
1,792 deterministically mutated groups match14,336 original-C queries. In a
same-image cold-group comparison against eight NR54 scalar calls, grouped
payload reads total4,684,772 bytes versus29,257,988, with238,302 physical read
calls versus2,165,824. This measures that host corpus, not game-frame speed.

`NativeIndependentGroupCache.c` keeps128 program bytes plus a12-byte header in
command batch90..229, leaving the emitter in0..89. The new runner validates
ownership/disjointness of the entire250-byte batch, restricts emission to at
most90 bytes and resets the cache on every field. The context grows from26 to
28 bytes; there is no new static SRAM or SPI asset allocation. Data images and
all14 allocations are unchanged (minimum2,617 bytes free).

The generated private field row entry installs the cache pointer only after
glyph scratch is dead and invalidates the cache at fineY0. The private
foreground memo invalidates it on every key miss. Reuse requires the same
reader, epoch, complete class/origin key and a genuine normalized foreground
memo hit. Virtual actor behavior is unchanged. A private tagged descriptor
links the grouped lookup to its paired cache decoder; its bytes0 make the
original scalar decoder reject accidental public dispatch. Public row/actor
APIs retain their original scalar paths. Both decoder implementations keep
the original physical crop16-to-crop8 displacement in the actor wrapper.

Both compiler variants execute128 full grouped preparations across all14
catalogs, both colors, buffers and erase policies, including overlapping
Mac/referee fields. All foreground bytes,144 semantic rows per field and
entire command buffers equal the previous independently checked C fixtures.
Only the back commands change. Tests inject18 read faults, including the
first/middle/last actual grouped metadata transfers, nine write faults, nine
preflight rejections and three fresh-production recoveries per compiler.
The recovery cases interrupt grouped reads, not just the earlier foreground
stage. Actual publication and old-front/source immutability are checked.

The grouped C cache decoder passes a separate3,122-case AVR comparison with
`NativeIndependentCachedDecode.s` on each compiler. This includes all fine-Y
positions, header/status/address boundaries, randomized program bytes and
24 epoch changes injected during the actual private program loads. The ASM
uses ten saved registers, no local frame or SPI, and takes199..225 clocks;
the C variants take376..431. The selected ASM live links additionally execute
12 focused match13 fields per compiler covering ordinary virtual actors,
clipped referee and the physical overlap. These are the call paths affected
by replacing the cache decoder; the complete128-field grouping suite uses the
portable cache decoder. Do not describe the ASM live subset as all14 profiles.
Selected publishers also pass174 cases per compiler with both incoming IRQ
enable states, all metadata stores observed under cli and IRQ I restoration.
This is not execution of a physical preempting IRQ.

In the overlapping referee/Mac frame, metadata payload reads fall from4,990
to1,258 and total payload reads from6,563 to2,831. The grouped GCC16 full
preparation falls from1,062,444 to621,720 clocks; the selected ASM decoder
reduces the tested overlap cases further to about614K clocks. The payload-only
serial floor is now69,616 clocks instead of129,328. Actual CPU preparation
still exceeds the optimistic124,439.67-clock window by a large margin.

Ordinary virtual-actor fields incur a small cache/invalidation overhead, and
Sandman remains about504K clocks. Its measured frame has no physical NR54
lookup, so the grouping optimization does not address its main cost. Exact
input/foreground/field caches and conservative dirty-row command reuse have
not yet been ported to this immutable backend. These missing hot paths and
the remaining C/group/foreground/per-row overhead must be addressed before
claiming whole-bout speed or an across-the-board improvement.

Both builds preserve all eight calibrated graphics sections byte-for-byte at
their original addresses. No new actual raster/HUD/crowd/field469/whole-bout
proof or original-ROM execution is performed here. Complete game/IRQ/audio
flash and SRAM integration, all critical code in assembly and perfect Mac
mechanics remain incomplete. Production PO_NATIVE_VIDEO stays0; the release
is unchanged. Final shipping still requires one padded PUNCHOUT.UZE using
packrom dependency= with embedded assets and no EEPROM/runtime sidecars.
