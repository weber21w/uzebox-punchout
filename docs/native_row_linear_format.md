# Native row storage and lookup (NR45 / PN45)

This is a tested component and data layout, not a playable release. All 14
resident images are exactly 131072 bytes; Sandman has the smallest remaining
space, 543 bytes. The full diagnostic campaign link is 68908 bytes against a
61440-byte flash limit. Live publication, field 469, full native foreground,
main plus IRQ stack usage, and whole-bout pacing remain unverified. Deployment
still requires one padded UZE with its `dependency=` payload embedded.

## Linear predictive metadata

NR45 keeps the exact logical root, case, foreground dictionary, mask and
predictive operand bytes described in [NR44](native_row_predictive_format.md).
It removes the independent LZ blocks and stores the logical bytes directly
after a 20-byte header. All integer fields are little endian.

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 4 | `NR45` |
| 4 | 1 | Opponent profile, 0 through 13 |
| 5 | 1 | Zero; no compressed block shift |
| 6 | 2 | Glyph class count |
| 8 | 2 | Logical byte count |
| 10 | 2 | Zero; no block directory |
| 12 | 2 | Physical logical-data offset, 20 |
| 14 | 2 | Logical foreground dictionary offset, `3*(classes+1)` |
| 16 | 2 | Calibrated blank drawing word address |
| 18 | 1 | Foreground dictionary key count |
| 19 | 1 | Compact mask layout version, 1 |

Physical size is exactly logical size plus 20. Logical pointers address bytes
after this header. They do not include the header or physical segment gaps.
The packer's `chunk_shift=4` report field is only a reader-cache hint for the
shared verifier; it is not a wire-format compression field.

PN45 replaces the image header magic with `PN45` and the allocation directory
magic with `NR45`. The directory remains at 31630 (`EXTRA+398`) and uses the
PN44 structure: magic, 704-byte slot stride, one-byte segment count, two-byte
total physical size, then address24/length16 per segment. Each segment stays
within one SPI bank. Stream offsets are cumulative segment lengths.

All original pixel/audio records and their physical addresses are retained.
The eight crowd slots remain at 33280 with 704 bytes each, ending at 38912.
An old 1024-byte-slot consumer would overwrite metadata. Neither an old loader
nor an NR44 LZ reader can consume PN45. The drawing word addresses still bind
the v42 ELF and must be regenerated after the final target is relinked.

The linear streams cost only 149 more bytes for Sandman than NR44 and avoid
repeated LZ decompression on case/dictionary/payload accesses. They still fit
all 14 images. The sampled GCC 7.3 LTO combined point lookup maximum is 56774
clocks, compared with 173409 in the abandoned LZ experiment. These are sampled
component measurements, not a frame or whole-bout timing guarantee.

## Actual C implementation

`PunchOutNativeRowStorage` owns no static SRAM. Its caller supplies 28 bytes of
AVR state and a 16-byte cache. Init validates the image/header/directory ABI,
segment bounds and overlap, cache exclusion and stream size. Reads translate
logical offsets through the persisted segment directory and split physical
reads at segment boundaries. Format and I/O errors stay latched until Init;
interruption errors are retryable. Each operation has at most three attempts.

`PlayableNativeRows.c` supplies the actual kernel `SpiRamReadInto` provider and
the existing volatile `po_epoch`. Compiler memory barriers bracket epoch
reads, including under LTO. State and result buffers must survive video IRQs.
The cache may use IRQ scratch only if every clobber increments the epoch.
This does not establish scratch ownership or prove the combined stack budget.

`PunchOutNativeRowLookup_Find` resolves the seven-byte glyph/origin/fine-row
key and exact foreground bytes. It checks actor roles, clipping, case flags,
dictionary exceptions, masks and payload bounds. Direct roots accept only
unclipped solo actors. Unknown inputs return failure without changing output;
malformed metadata additionally latches the storage error. It supplies a
seven-byte AVR selection descriptor, not an approximate pose or capture ID.

With `PO_NATIVE_ROW_STORAGE=1`, the predictor stores a reader pointer in its
27-byte caller-owned state. `BeginStorage` plus `Next` decodes a vector once.
`DecodeStorage` checks an entire vector before committing its selected row.
A failed byte read remains latched in the predictor even if a later storage
read could recover. Discard a failed inactive command buffer. These APIs do
not yet apply live origins/camera or publish raster commands.

## Verification

Both GCC 7.3 and GCC 16.1 LTO builds pass the real SPI assembly and physical
AVR stack tests. Each combined test checks 272 selected rows, 112 complete
context-based vector batches, 2453 strict direct-root rejections and 14
predictor abort/recovery cases. Both C host runs compare all 14 source models
and the existing 8566-field captured corpus using the independent pixel oracle.
That corpus has full native foreground coverage for Joe and Kaiser only.
Profile 10's existing opaque-color palette projection assertion stays enabled.

The storage tests read every logical byte of all 14 images, reject 23 malformed
setups and the wrong slot ABI, and inject cache/SPI interruptions including
every instruction position of a cache-hit read and epoch wraparound. No new
static SRAM is used. The full build uses GCC 16.1: its combined lookup test's
maximum measured stack is 202 bytes, excluding caller storage and real IRQ
nesting. The diagnostic campaign leaves 297 bytes of stack address space.
That is not a safe stack watermark proof.

Two allocated-image raster fields also retain exact body pixels and video,
sync and audio times/values at 352833 clocks per raster call. They still use
host row selection, oracle erase and constant upper HUD/crowd, so they do not
prove that the C lookup fits a live field.

## Reproduce

```sh
python3 tools/pack_native_row_linear.py --source build/native-row-predict-compact-v44 --output build/native-row-linear-v45
python3 tools/allocate_native_row_lookup.py --layouts build/native-state-forest-v42 --lookup build/native-row-linear-v45 --crowd-bound build/native-crowd-capacity-v44 --output build/native-row-linear-allocated-v45
python3 tools/test_native_row_storage_avr.py --layouts build/native-row-linear-allocated-v45 --lookup build/native-row-linear-v45 --lto --output build/native-row-linear-storage-lto-v45
python3 tools/test_native_row_c_lookup.py --layouts build/native-row-linear-allocated-v45 --packed build/native-row-linear-v45 --lto --output build/native-row-linear-c-lookup-lto-v45
AVR_BIN=/home/datastream/toolchains/avr-gcc-16.1.0-x64-linux/bin python3 tools/test_native_row_storage_avr.py --layouts build/native-row-linear-allocated-v45 --lookup build/native-row-linear-v45 --lto --output build/native-row-linear-storage-gcc16-v45
AVR_BIN=/home/datastream/toolchains/avr-gcc-16.1.0-x64-linux/bin python3 tools/test_native_row_c_lookup.py --layouts build/native-row-linear-allocated-v45 --packed build/native-row-linear-v45 --lto --output build/native-row-linear-c-lookup-gcc16-v45
```

These commands create intermediate fixtures and test ELFs. They do not create
a cartridge or authorize runtime data sidecars.
