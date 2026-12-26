# v123: grouped payload decoding in assembly

The previous v122 turn was progress. This turn also changes the implementation:
`src/NativeIndependentGroupPayload.s` replaces the grouped payload loop and raw
record expansion. The graph resolver and its outer epoch/publication contract
remain the original C specification. The full goal remains **active and
incomplete**; no new game release is shipped.

The selected producer components are
`build/native-group-payload-renderer-{avr,gcc16}-v123`, built by
`tools/build_native_group_payload_renderer_v123.py` and
`tools/generate_native_group_payload_v123.py`. These derive from the frozen v119
sparse producer. The packed v122 graphics component remains a separate, bound
checkpoint; its maps/relocated images are not silently mixed into this producer.

## Implementation and invariants

The raw expander checks flag combinations, exact encoded length, source ID
bounds, nonzero A/B PCs and their word-address limits before writing any program
byte. It then writes the same 16-byte program directly, avoiding the C helper's
temporary program. Its private raw bytes and caller program are disjoint, as in
the real grouped payload caller. Failure leaves the destination unchanged and
sets the same reader error. Only Y needs saving; actual expander stack usage is
two bytes versus13 for the standalone original C expander.

The payload routine retains the104-byte raw frame, validates the entire offset
table, and expands only the wanted records at their original fine-Y slots. It
advances masks instead of repeatedly deriving shifts and addresses. Payloads
of105..255 bytes retain the original scalar decoder path, including acceptance
when an unused padded record is malformed. The logical read calls and their
order, resulting reader state, untouched inactive slots and partial private
scratch on failure match C. No extra metadata, pixel-source or command SPI
transfer is introduced.

The public group wrapper still checks the epoch before accepting its mask. The
producer still checks window/epoch/owner before commitment and publication.
Caller workspace/capacities, IF01 layouts and source images are unchanged.
There is no new static SRAM, caller SRAM, SPI allocation, EEPROM or runtime
sidecar. Other critical resolver/coordination code still contains C.

## Parser comparisons

`tools/test_native_group_payload_v123.py` passes **8,118 actual C/ASM AVR
comparisons per compiler**. Its logical-read provider is explicitly logged and
simulated; this unit is not a kernel SPI or physical interrupt test.

Coverage includes all256 flag bytes at lengths0..13, every larger rejected
length, operand boundaries, seeded malformed records, all1,771 unique current
metadata payloads from all14 images, every nonzero fine mask with wanted-mask
variations, mutated payloads, the scalar large-payload fallback, logical bounds,
sticky/retryable reader errors and read-failure/interruption cases. Return
values, reader state, every output byte, logical reads, memory guards and
caller ABI match. Failed expansions never write their destination.

The common result digest is
`cbaaa7c8f49719806786e6c727c170a55262e91fc48fa80e97a20d2a4352b627`.
All valid catalog payloads are faster in the isolated test: savings285..1366
clocks on GCC7 and294..1099 on GCC16. Those differences include the common test
provider; they do not substitute for frame measurements. Some malformed raw
expansions cost up to14 extra clocks, so this is not an all-input speed claim.

## Real producer and interruption recovery

The unchanged `tools/test_native_sparse_renderer.py` runs the actual
FG/mapper/glyph/row/batch producer and kernel SPI code on captured ROM inputs.
Scope remains three profiles0/11/13, tired0, five base fields on GCC7 and20 on
GCC16 with both buffers and erase settings. All foreground/semantic rows and
command streams match the original C reference and the actual complete producer.
Modes, dirty masks, SPI read/write counts and command hashes match v119. Existing
SPI/skip/ready-last/alias faults and cold recovery remain checked.

The new `tools/test_native_group_payload_live_v123.py` specifically uses the
captured match13 referee frame146, where the grouped payload really executes.
For each compiler it injects epoch, window-close and owner changes at raw
expander entry, the first validated destination store and its return: **nine
actual failed preparations**. Each preserves the old front and caller field,
rejects publication, and is followed by **actual fresh-epoch cold production**
matching the full reference stream. The test asserts that every intended site
was reached. These are instruction-site changes to ISR-visible state, not
execution of a physically preempting raster ISR.

| Measured resource/case | GCC7 before → after | GCC16 before → after |
|---|---:|---:|
| Producer component flash | 62,854 →62,534 | 62,128 →61,976 |
| Flash saved | 320 bytes | 152 bytes |
| Static data | 58 →58 bytes | 58 →58 bytes |
| Maximum component live stack | 432 →409 bytes | 460 →452 bytes |
| Referee frame146 cold preparation, buffer0/erase0 | 644,777 →637,251 clocks | 639,096 →630,191 clocks |

This cold frame improves by7,526 /8,905 clocks. Some other preparations have
small regressions from the compiler/layout changes; the checkpoint records
every measured difference rather than claiming universal improvement.

Sandman's existing32-row updates do not meaningfully exercise this parser in
the selected fixtures. GCC7 changes185959/171502/173198 to185958/171501/173197;
GCC16's best remains170966 clocks. Thus **this does not close Sandman's
preparation deadline**. Work must now address the code actually consuming its
time, as well as the larger renderer/graphics footprint.

## Target and completion limits

The producer components still exceed packrom's61,440-byte application limit,
and their highest load ends are64,858 /64,688, inside the reserved boot region.
They still lack the complete relocated legacy drawing dependency identified
in v120/v121. Their old calibrated semantic maps are intentional test inputs,
not a complete executable raster layout. The separately passing v122 graphics
component has50,328 allocated bytes and cannot simply be appended to them.
Complete graphics/renderer/game/HUD/crowd/menu/audio/kernel integration and
actual flash/SRAM/IRQ fit remain unproved.

No new original-ROM execution or complete Mac movement parity is claimed.
Physical field469 handoff, original full raster graphics, whole-bout pacing
and a full preparation deadline remain unverified. Production
`PO_NATIVE_VIDEO` remains zero. The existing padded release is unchanged:
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.

Final distribution must remain one padded `PUNCHOUT.UZE` with packrom
`dependency=` embedded assets, no EEPROM and no separate runtime data files.
Checkpoint: `tools/audit_native_group_payload_v123.py` →
`build/native-group-payload-verification-v123.json`.
