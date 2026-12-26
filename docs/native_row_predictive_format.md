# Native row predictive components (NR44 / PN44)

This checkpoint is historical. The selected candidate is now the linear
[NR45 / PN45 layout](native_row_linear_format.md), with an implemented C SPI
reader and semantic lookup. The predictive operand and compact mask encoding
below is retained by NR45; the NR44 LZ container and capacity figures are not.

These are component formats, not a playable release. The current allocation
contains all14 resident images at131072 bytes each, including the compact row
lookup; minimum remaining space is692 bytes. Native foreground coverage,
runtime lookup, HUD/crowd publication, field469, complete bout pacing and final
flash/stack limits remain unverified. Deployment still requires one padded UZE
with an embedded dependency payload, never runtime sidecars.

## NR44 lookup stream

The physical block directory, strict semantic keys, exact foreground dictionary
and root/case structures are the same as [NR43](native_row_packed_format.md).
The magic is `NR44`; header byte19 is the layout version. Version0 is the
historical first predictive trial. The selected version1 uses compact masks.

A version1 vector starts with a tag. Bits6..7 select its masks:

| Mode | Valid fine rows | Empty-foreground-only rows |
| --- | --- | --- |
| 0 | 255 | 0 |
| 1 | 255 | 255 |
| 2 | 255 | Next byte |
| 3 | Next byte | Following byte |

The low six tag bits hold the predictor payload length. Value63 escapes to a
following byte containing the full length, before the optional mask bytes.
The payload follows. Its row count is the valid mask's population count.
An exception retains the NR43 ID/anchor/fineMask/size header, followed directly
by the predictor payload; its fine mask supplies the count. There are no trace
IDs or probabilistic fingerprints.

Predictors reset to zero at each independent payload and retain their values
across rows that do not use a given operand. Bits are read least significant
first, across byte boundaries. Reading-order prefixes select the row form:

- `0`: one A drawing.
- `10`: SPI only.
- `110`: blank.
- `111`: a two-bit numeric mode follows. Mode0 is SPI+A, mode1 is SPI+A+B,
  mode2 is A+B, mode3 is SPI+KO followed by one bit selecting one or two drawings.

An SPI normal address starts with a bit: zero adds the following seven bits to
the previous address; one reads an absolute17-bit address. Its X position uses
the position coding below. One bit records camera following and another selects
an optional absolute17-bit tired address; otherwise tired uses normal.

Each drawing word address starts with a bit: zero adds a five-bit unsigned delta
to that drawing slot's prior address; one reads an absolute14-bit A address or
15-bit B address. The corresponding position follows. Position codes0,1,2 mean
previous minus1, unchanged, plus1 modulo256; code3 reads an absolute byte.

All address bounds are checked. Unused padding is zero and at most seven bits;
the decoder must consume the complete declared payload. Calibrated A/B entries,
KO marks, sprite-window phases and normal/tired pixel addresses remain exact.
The allocated pixel records, their addresses and RGB tables do not change.

`PunchOutNativeRowPredict_Decode` validates a whole payload before writing its
selected16-byte result. `Begin`/`Next` instead use25 bytes of caller-owned AVR
state and one16-byte row result, so a publisher can process the vector once.
On stream failure, discard the incomplete inactive command buffer. These APIs
do not provide a logical-byte/SPI-block backend or a safe publication protocol.
No static SRAM is added. The128-byte block cache is a separate caller resource.

## Eight704-byte crowd slots

The existing cache reserves eight1024-byte entries. Each holds an eight-byte
header,64 bytes of bounds, and the changed triplet bytes from32 crowd rows.
`probe_native_crowd_capacity.py` uses each existing opponent pose's actual
allocated row phase and pixels, then checks all three common X phases and every
vertical32-row window. The largest packet is685 bytes; all fit in704 bytes.
Right-edge clipping reduces that bound. Valid nonnegative raster X remains a
precondition of the existing compositor. Arbitrary new OAM artwork is outside
this proof and must be revalidated.

The cache retains eight entries, the same keys and replacement policy. This
recovers2560 bytes per image. `TripletCrowdCache.h` defaults to1024 for legacy
images; `PO_T3_CROWD_SLOT_BYTES=704` explicitly selects the new layout. Both
direct and associative source paths use the same slot-address helpers. The
default helpers compile to byte-identical AVR instructions; the704-byte index
calculation costs more clocks, so whole-bout timing still needs testing.

## PN44 allocated images

`allocate_native_row_lookup.py` creates the new `PN44` image ABI. Every image is
exactly131072 bytes. No pixel/audio record or glyph page moves. The cache remains
at33280, now ends at38912, and the freed tail plus existing holes holds the NR44
stream in bank-contained segments. Every other owned byte stays unchanged,
except the explicit image magic and new directory. Existing initial cache slots
must be empty; seeded inputs require a separate, verified seed relocation.

At `EXTRA+398`, a directory contains:

| Offset | Size | Meaning |
| --- | --- | --- |
| 0 | 4 | `NR44` |
| 4 | 2 | Required crowd-slot stride,704 |
| 6 | 1 | Segment count |
| 7 | 2 | Total physical NR44 stream bytes |
| 9 | 5 per segment | Three-byte physical address, two-byte length |

Stream offsets are cumulative segment lengths. A consumer must validate this
directory and select704-byte crowd slots before touching the cache; old
1024-byte-slot runtime code would overwrite lookup data. The backend is still
to be implemented. Drawing addresses in the stream are bound to the selected
ELF and must be regenerated when that ELF changes.

## Reproduce

```
python3 tools/pack_native_row_predict.py --source build/native-row-packed-all-v43 --compact-masks --output build/native-row-predict-compact-v44
python3 tools/probe_native_crowd_capacity.py --layouts build/native-state-forest-v42 --output build/native-crowd-capacity-v44
python3 tools/allocate_native_row_lookup.py --layouts build/native-state-forest-v42 --lookup build/native-row-predict-compact-v44 --crowd-bound build/native-crowd-capacity-v44 --output build/native-row-allocated-v44
python3 tools/test_native_row_predict_packed.py --packed build/native-row-predict-compact-v44 --output build/native-row-predict-compact-pixels-v44
python3 tools/test_native_row_predict_avr.py --packed build/native-row-predict-compact-v44 --output build/native-row-predict-compact-avr-v44
```
