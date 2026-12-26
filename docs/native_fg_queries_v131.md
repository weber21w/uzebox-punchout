# Actual foreground query costs, v131

This audit observes the unchanged v130 AVR producer and real kernel SPI
routines in the repository CPU/SPI model. Both compilers cover five base
fields, 37 successful cold/hit/changed preparations and 280 foreground
lookups. Scope is profiles 0/11/13, tired 0, buffer 0/erase 0. These reuse existing
executed-ROM snapshots; no new ROM, hardware, raster or bout run is claimed.

The observer follows physical return frames through the matcher and decoder,
recording complete keys, immutable index namespace, generation, raw fixed
payloads, outputs, return masks, SPI payload counts and instruction clocks.
It does not intercept results or change AVR code. Original foreground/command
comparisons remain enabled, and preparation clocks and transfer counts match
the corresponding v130 results. All 280 recorded vectors per compiler are
also decoded independently from their raw payload, anchor, fine shift and
index bounds. Matching canonical keys reproduce matching raw payloads.

| GCC7 Sandman update | Full preparation | Foreground lookups | Decode within lookups |
| --- | ---: | ---: | ---: |
| 46 | 175,234 | 22,259 in 5 calls | 4,040 |
| 47 | 161,157 | 16,448 in 4 calls | 3,232 |
| 48 | 162,853 | 18,144 in 4 calls | 3,232 |

Even replacing just those lookups with a zero-cycle operation leaves update 47
at 144,709 cycles in GCC7 /144,009 in GCC16, above the optimistic 124,439-cycle
component window by 20,270/19,570. A real key cache needs namespace/lifetime
checks, key comparisons and transfer/decode work, so its saving is smaller.
This bounds a lookup-only cache, not every possible renderer redesign.

The report includes illustrative 4/16/32-slot host LRU and direct rotate-XOR
simulations for full-result and canonical-payload keys. Its 64-byte record
read model charges 1088 SPI-model cycles including command/address bytes;
payload hits retain the measured decoder cost. Misses add an original lookup
and modeled invalidation/data/ready writes. Hash/compare/namespace CPU work
and actual allocation are omitted. These figures are prospective models,
not implemented cache performance or a full-speed claim. Slot data alone
would use 256/1024/2048 bytes, plus additional metadata; no SPI space is
allocated or image format changed here.

The actual trace identified repeated checked transactions and 16-byte key
chunks as a direct optimization target. The next candidate uses the unused
tail of the already owned 432-byte foreground arena for 32-byte key reads,
while retaining header validation before reading a key. No persistent cache
is selected by this audit. Whole-application fit, complete graphics/raster,
original-ROM-perfect Mac mechanics, field 469, real deadlines and whole-bout
pacing remain incomplete. The padded release is unchanged; final packaging
still requires one `.uze` with embedded packrom `dependency=` assets, no
EEPROM and no runtime sidecars.

Tools: `tools/trace_native_fg_queries_v131.py` and
`tools/audit_native_fg_queries_v131.py`. Bound results:
`build/native-fg-query-verification-v131.json`.
