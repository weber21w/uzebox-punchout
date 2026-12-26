# Sparse row traversal (v119)

The selected assembly Visit loop now advances to the next eight-row boundary
when a dirty-mask byte is zero. It invalidates the same private class memo as
the original skipped rows. No callback, row composition or command write is
omitted for a selected row. The mask is caller-owned and immutable during the
transaction. Nonzero bytes use an eight-byte flash bit table instead of a
variable shift loop.

Entry, selected-row and callback admission checks remain. An empty final group
also receives an explicit final window/epoch check before returning success;
the parent transaction still checks ownership and admission before commit and
publication. This avoids relying on a missing next iteration to detect an
interrupted final skip. It strengthens that private late-failure check without
changing successful output. No foreground reuse or shared-cache ownership
assumption is added.

`tools/build_native_sparse_renderer.py` derives new row sources from frozen
v118. Selected component flash is 62,854 / 62,128 bytes on GCC7/GCC16, up
54 bytes each. Static data remains 58 bytes, delta state 38 and workspace 448.
All eight calibrated graphics sections keep exact bytes and addresses. Normal
overlap and 64-KiB checks remain enabled. The same 14 x 131,072-byte images and
minimum free space 2,617 bytes need no new SPI allocation. Complete application
fit is still unproved.

`tools/test_native_sparse_loop.py` extracts the actual old and new Visit loops,
using a recorded callback and an explicitly stubbed row composer only for this
control-flow unit. Both compilers pass 1,293 cases and 46,142 callback records
each: every row selected individually, all 256 byte patterns at the first,
middle and final mask groups, boundary runs, 256 seeded masks, null arguments,
full masks, the no-reuse full path and callback failures. Callback order,
source cursor, gap invalidation and all caller state match the old loop.
Six additional logical interrupt cases reject epoch/window changes at the
empty, advance and final-tail sites. ABI, physical stack and arena guards pass;
old/new unit stack remains 82 bytes. The result digest is identical:
`d9ec5d6dc11cc431afb3f63230900bd7ff0d4522ef3a51664bd33503a1063f73`.
This isolated unit does not prove real graphics or complete preparation speed.

`tools/test_native_sparse_renderer.py` executes the actual full renderer and
batch emitter. It retains the existing live scope: three profiles (Joe,
Sandman and match 13), two referee fixtures, tired=0; five base fields on GCC7
and 20 on GCC16, with both buffers and erase modes on GCC16. The original
42 / 168 reuse preparations compare against complete original-C rows and
foreground, and against actual complete production on captured ROM inputs.
Dirty masks, commands, SPI transfer byte counts, old front and source pixels
must remain unchanged.

New full-pipeline instruction-site fault tests interrupt each of the three
skip sites with epoch, window-close and owner changes on Sandman's captured
update 47. They check unchanged caller output/front data, rejected publication
and actual cold recovery to the exact complete command stream. GCC7 adds
nine such failures/recoveries; GCC16 adds 36 over both buffers/erase modes.
The prior SPI faults, ready-last recovery and delta-tail alias rejections
remain. These mutate ISR-visible state in the actual AVR code; a physical
preempting raster ISR is not executed.

On GCC7 the three tested Sandman 32-row updates change from
194,307 / 179,407 / 181,103 to 185,959 / 171,502 / 173,198 clocks. Gains are
8,348 / 7,905 / 7,905 clocks. Cold/full fallback and exact hits remain unchanged
in that run. See the bound audit for final compiler-specific ranges. Every
tested changed preparation still misses the approximately 124,440-clock
component window, which does not include full game/audio/IRQ integration.

The full goal remains ACTIVE / INCOMPLETE. Complete Mac movement parity on
AVR against ROM/fuzz, application flash/SRAM/audio/IRQ fit, physical graphics,
field-469 handoff and whole-bout pacing remain unverified. Other critical
coordination/protocol/IO code still contains C. Production PO_NATIVE_VIDEO is
zero and no new playable/full-speed release is shipped. The padded existing
`dist/128k/PUNCHOUT.UZE` is unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution remains one padded UZE with `packrom dependency=` embedded
assets, no EEPROM and no runtime sidecars.

Verification entry point: `tools/audit_native_sparse_v119.py`;
report: `build/native-sparse-verification-v119.json`.
