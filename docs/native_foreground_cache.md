# Exact foreground reuse (v67)

The goal remains active and incomplete. No production frontend is selected,
no new cartridge is shipped, and physical field 469 and whole-bout pacing
remain unverified. Final deployment still requires one padded PUNCHOUT.UZE
with packrom dependency assets, no EEPROM and no runtime sidecars.

## Exact reuse within the actual memory limit

`allocate_native_foreground_cache.py` extends the real DP66/FG64 layouts with
FC67. All fourteen images remain exactly 131,072 bytes. It uses 212 previously
zero bytes in the existing extension and allocates a 49-byte tail from a real
hole. Sandman retains 485 free bytes. Every existing ROM, graphics, audio,
source-cache, command-buffer and metadata region remains byte-identical;
there is no relocation or reduction in game content.

FC67 occupies EXTRA+76 through EXTRA+87. It contains magic, match, version,
three-byte tail address, reserved byte, validity byte and reserved byte.
The validity byte is EXTRA+86 and starts zero. The first 200 snapshot bytes
occupy EXTRA+88..287; the remaining 49 use the allocated tail. The canonical
zero source at EXTRA+288 is unaffected.

The 249-byte snapshot contains OAM bytes 12..255 followed by sprite height,
low FE bank, high FE bank, match and scroll. These are the complete inputs
used by the foreground resolver; it ignores OAM entries 0..2 and the caller's
initial source.y. Reuse requires every snapshot byte to match. No hash,
frame number, pose selector, controller history or RAM repair selects a row.

Select `NativeForegroundRowsCached.c` INSTEAD OF the original
`PunchOutNativeForegroundRows.c`, and link `NativeForegroundCacheCheck.s`.
The selected unit includes the original resolver unchanged under an internal
uncached entry name. All writers of private pose scratch must use this cache
entry or invalidate FC67 before writing. The pose table must stay private to
this producer; it is not the published raster command/source buffer. The
resident image/directory and working OAM remain stable during preparation.

The API, 324-byte temporary workspace, six-byte frame token and persistent
432-byte table are unchanged. There is no additional static SRAM. The hot
snapshot comparison is assembly with no saved registers or local buffer.
Cache coordination and the cold resolver still contain C. Full target SRAM,
nested IRQ stack, physical SPI admission and the final frontend are unproved.

## Publication and failure ordering

A hit revalidates the staging directory and snapshot range, reads and exactly
compares all snapshot bytes, then returns a fresh token in the current epoch.
It performs no SPI writes. An overwritten IRQ workspace or new epoch does
not invalidate the persistent exact snapshot/table, provided preparation has
been admitted again and all inputs still match.

A miss writes validity zero BEFORE any table write. It runs the complete
existing resolver, then stores all snapshot bytes, and writes validity one
last. The returned frame remains invalid until these operations succeed.
Interrupted table/snapshot writes cannot authorize reuse of a partial table.
An interruption at the final validity write may leave a complete valid cache
in SPI, but the failed caller still receives no ready frame. The next admitted
call can safely check/reuse those fully committed bytes.

Runtime checks reject malformed headers and tail overlap with staging,
index, both source caches, command buffers, packet and NR52 metadata. The
allocator additionally proves separation from every immutable region. This
is not a general integrity checker for arbitrary modified cartridge images.
Epoch/window checks detect failure; they do not prevent a competing ISR from
stealing SPI. The frontend still must establish real exclusive admission.

## Measured verification

Both GCC 7.3 and GCC 16.1 execute the selected AVR path with real kernel SPI:

- All 22 sampled fields across all fourteen profiles match every staged byte
  against the original FG62 scalar resolver using its original images.
- Cold writes are exactly 683 bytes: validity zero, 432 table bytes, 249
  snapshot bytes, validity one. All other SPI storage and OAM remain unchanged.
- Each immediate exact-input reuse survives an overwritten 324-byte workspace
  and changed epoch, returns the current token and writes zero SPI bytes.
- 5,164 assembly/C snapshot comparisons per compiler cover every byte and bit,
  all OAM/configuration seams, truncated ranges, null pointers, guards and ABI.
- Ten interrupted transfer cases per compiler cover snapshot read, validity
  invalidation, table write, snapshot write and final commit, each with epoch
  wrap or window closure. Every failed frame is unready; retry recovers the
  exact table and snapshot. Eleven malformed FC67 headers reject before writes;
  seven changed OAM/configuration cases cannot falsely hit the old snapshot.

| Sandman foreground stage | GCC 7.3 clocks | GCC 16.1 clocks |
|---|---:|---:|
| Previous full resolver | 142,380 | 141,628 |
| New cold resolver plus snapshot commit | 164,588 | 162,852 |
| Exact-input reuse | 18,193 | 17,696 |

Across all 22 samples, hits take 18,129..18,327 / 17,495..17,696 clocks.
Cold work remains over the optimistic preparation allowance on several fields;
this does not establish full speed. Component stack maxima are 129/119 bytes,
not main-plus-IRQ bounds. Linked stage-test text is 11,562/11,524 bytes,
compared with 9,620/9,892 before this cache. These executables retain reference
test roots; this is not a whole-target flash delta or fit result.
Initial assets deliberately start invalid, so the
first live frame still needs the cold path unless exact handoff initialization
is implemented and proved separately.

## Additional measured source-cache policies

`NativeRetainedCommands.c` and `NativeRetainedCommandPush.s` are an optional
complete-source policy, selected instead of the DP66 command coordinator and
Push. Every nonzero source is retained as a full 22-byte row, using the SAME
144 slots and 448-byte work. Misses defer to Finish after all future sources
have been pinned. At most 144 distinct sources occur in 144 semantic rows.
The assembly miss path no longer reads/describes/plans direct literals.

This reduces the warm fixture from 223,183/215,094 to 136,143/136,154 clocks,
but a changed masked pose grows from 357,830/341,347 to 620,935/591,491.
It remains unselected. Cold pose changes must improve before this policy can
be adopted. No fields are dropped or delayed to conceal the extra work.

`NativeSourcePairFlat.c` and `NativeSourceFlatProbe.s` implement another
unselected experiment: a 160-cell open-addressed index in the same workspace,
using empty/tombstone markers, full-ID comparisons and bounded scans. The
assembly probe passes 6,500 C differentials per compiler, including 144
colliders, every occupied slot, all-tombstone scans, malformed cells, pin-time
epoch faults, outputs and ABI. The final mixed hash lowers the warm fixture
to 130,034/129,908 clocks but makes the changed pose still slower at
779,097/741,678. This experiment is NOT a production selection.

Both source-policy variants retain the complete paired test scope: five
352,833-clock fields with identical RGB/timestamps/sync/audio, unchanged old
front after partial private-pixel failure and recovery, all fourteen images,
28 cold cache fills, 3,584 assembly/C Push comparisons, 12 transfer faults and
rejected stale/invalid publication. Those tests use semantic fixture inputs,
synthetic upper/crowd rows and calibrated font placement. They are not full
live fight graphics or physical field-469 evidence.

Fresh FC67-layout host replay uses the real embedded seed and production
sparse ROM reader, compares movement state, working/display OAM, mapper state
and 211 Mac PPU shadow bytes against executed ROM NMIs, and never
resynchronizes during a bout. Its frontend is still the host test frontend;
it does not execute the new cache, prove AVR frame time or cover the entire
composited game's source catalog.

Current aggregate: `python3 tools/verify_native_v67.py`. The remaining work
includes a complete production frontend/link, cold-path speed, physical SPI
admission, final font relocation, whole-game graphics/catalog coverage,
physical field-469 gameplay and normal/SLOW whole-bout pacing. The release
cartridge remains unchanged until those requirements pass.
