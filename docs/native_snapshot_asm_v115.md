# Snapshot and row-handoff ASM, v115

The goal remains active and incomplete. This checkpoint reduces repeated
snapshot and callback work without adding static SRAM, SPI allocation,
changing graphics or skipping game updates. Production remains on the old
renderer; there is no new shipping UZE.

The foreground-cache trace audit examined14336 captured fields. After
removing6017 identical-buffer inputs, the remaining8319 fields issued114570
full foreground queries. Ideal fully associative four- and six-entry caches
had no hits. Sixteen64-byte entries had78407 full-key hits or99276 canonical
key hits. Thirty-two entries increased those to80664/106491. This assumes
ideal LRU selection and full query streams; it is not a runtime cache or
measurement of speed. The larger candidates would need1–2KiB of SPI storage
and exact lookup/admission machinery. No such cache is added here. The tested
32-row Sandman case spends7100 CPU clocks in foreground vector lookup/decode,
against an81742-clock preparation deficit; SPI effects are separate.

NativeSnapshotSum.s computes the same modulo65536 byte sum as the C snapshot
protocol. It unrolls16 bytes, has no frame/static memory and handles an empty
NULL span without reading it. A512-byte test takes2286 clocks, versus5132
with GCC7 C and6156 with GCC16 C. This is an integrity checksum, not a
cryptographic operation; the original directory CRC checks remain unchanged.

The derived protocol still compares every configuration/OAM/shadow input and
validates its full checksum. It omits MarkOAM when its complete OAM comparison
is equal, MarkShadow when its complete shadow comparison is equal, and
MarkView when the sprite-zero Y and both viewports are equal. Those helpers
only OR changes into the dirty mask, so all three omitted calls are proven
no-ops. Source generation, canonical address pairing, epoch/owner/window
checks, invalidation and ready-last commit are preserved.

NativeImmutableSnapshotVisit.s replaces the partial-field C callback. Phase0
is a no-frame leaf: it checks the stream/reuse/mask/row/epoch contract, reads
the selected packed foreground triple and commits only the same row fields.
Phase1 saves three registers around the real checked batch emitter, then
updates row/processed counts. On either a wrong expected row or emission
failure it sets stream error3 and clears its phase, matching the C reference.
The first version missed the wrong-row error-state update; deterministic
leaf fuzz caught it and the final version corrects it.

Both compilers execute4175 direct C/ASM checks:518 sum lengths, overflow and
empty cases,144 fallback rows,432 emission outcomes, every value of state,
Y and phase bytes, NULL cases and1024 deterministic callback mutations.
The callback emitter is a recording stub only in this leaf unit. Separate
full renderer suites execute the actual ASM emitter/kernel SPI, compare all
command bytes against complete production and exercise interruption and
publication. The literal C callback reference is compiled outside LTO.

Both915-case actual-AVR protocol suites retain exactly the v113 result digest,
including all14 layouts,256 seeded input changes, namespaces, snapshot and
directory corruption, latch updates and interruption. No validation or
checksum field is removed for speed.

Live verification retains the v114 scope: Joe, Sandman and match13 referee
fixtures, tired setting0,5 base fields with GCC7 and20 with GCC16. GCC16
includes both buffers/erase widths. All foreground, semantic and command
bytes equal the previous verified fixtures and full preparations. Actual
alternating publication and174-case publisher tests remain separate checks;
no physical preempting raster IRQ or whole-bout replay is claimed.

The component uses62360/61764 flash bytes with GCC7/GCC16 and unchanged58
bytes of static data. Stream31, reuse34 and all existing arenas remain the
same size. All eight calibrated graphics sections are byte/address exact;
the same14*131072-byte IF01 images retain at least2617 free bytes. Complete
game/audio/IRQ flash and SRAM fit remains unproved.

Only identical inputs meet the optimistic124439.67-clock preparation window.
Changed fields still miss it. The goal still requires complete Mac movement
parity against executed ROM fuzz, physical field469 handoff, live HUD/crowd,
whole-bout pacing, all critical code in ASM and complete application fit.
Selected GCC16 measurements are30,186–30,192 clocks for identical inputs,
194,005–199,841 for the Sandman32-row updates,453,097–453,655 for Joe80 rows,
and554,214–572,707 for tested dense updates. All tested preparations improve
over the matching v114 cases, with identical SPI read/write payloads and
command bytes. These are component measurements, not complete game timing.
Fresh actual ROM sequencer execution compares20,528 cases against host C,
including36 handlers,23 ROM statuses and11,776 trajectory frames. The SPI
sequence-read callback is enabled, dispatch bytes are compared, and no
dispatch-byte exclusions are used. The test still excludes the hardware
stack, full contact/rewards/scheduler and video timing. This is functional
sequencer evidence, not complete AVR movement or whole-bout parity.
The final artifact must still be one padded PUNCHOUT.UZE with packrom
dependency= embedded assets, no EEPROM and no runtime sidecars.
