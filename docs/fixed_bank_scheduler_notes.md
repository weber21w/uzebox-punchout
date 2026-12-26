# Fixed-bank scheduler notes, v5

This pass corrected a bad working assumption from v3/v4: bank-0 `ptr3` is not enough to drive boxer behavior directly. The stronger path is the fixed-bank scheduler chain around `$B069`, `$B10A`, `$B139`, and `$B196`.

## Relevant frame call chain

The main fight frame in fixed bank 13 calls these routines in order:

```text
$A699: JSR $B069   ; profile script loader / dynamic table updater
$A69C: JSR $B10A   ; action-set selector gate
$A6A2: JSR $B196   ; pattern stream interpreter
```

## `$B069`: profile script loader

`$B069` uses zero-page `$31/$32` as a script pointer and `$33/$34` as a pointer-table base. Those four bytes are copied from the opponent profile block at `ptr4 + $48` during fight setup.

For bank-0 matches:

```text
Glass Joe       ptr4=$9316  $31=$940E  $33=$9452
Don Flamenco 1  ptr4=$94C3  $31=$96CA  $33=$9745
Don Flamenco 2  ptr4=$9523  $31=$96FA  $33=$974B
```

The loader can:

```text
FF dest count tableOffset   copy count bytes from word[$33+tableOffset] into $0500+dest
FE dest value               write one byte to $0500+dest
FD dest lo hi               write two bytes to $0500+dest
E1-EF addrLo addrHi data..  write low-nibble count bytes to absolute RAM
C0-CF marker                only run when marker equals $0311
D0-DF / E0 / F0-FC          gates, separators, or command families handled by fallthrough
```

The important output is `$0500`, which holds the dynamic pattern pointer slots and per-slot metadata consumed later by `$B10A/$B139/$B196`.

## `$B10A` / `$B139`: pattern-set selector

`$B10A` gates when a new opponent action set can be selected. `$B139` turns a selected set number into:

```text
$3B/$3C = pattern stream pointer loaded from $0500 + selectedPairOffset
$3A     = stream offset, reset to 0
$39     = sub-delay, reset to 1
$35/$36/$37 and $0580-$058D metadata updated from $0500 + selectedMetadataOffset
```

The live stream consumed by `$B196` is therefore usually something like `$9473`, `$949A`, `$9782`, `$9798`, `$97A2`, etc. It is not simply the earlier `ptr3` command group table.

## `$B196`: pattern stream interpreter

`$B196` is the next major transliteration target. Its rough command families are:

```text
00-7F  low command families selected by high nibble
80-8F  delay/select forms using low nibble or following bytes
90-EF  write N bytes to absolute RAM
F0     reselect pattern set via `$B139`
F1     clear `$36` bit 7 and continue
F2     compare zero-page/RAM value and branch/skip
F3     set loop counter `$3D`
F4     decrement loop counter `$3D` and branch/skip
```

The v5 tools now generate two traces:

```sh
python3 tools/trace_bank0_profile_vm.py rom.nes > docs/bank0_profile_vm_trace.md
PYTHONPATH=tools python3 tools/trace_bank0_pattern_streams.py rom.nes > docs/bank0_pattern_stream_trace.md
```

## Current C status

`src/PunchOutScriptVM.c` contains a direct C transliteration of the `$B069` profile-script loader. It is not wired into the live fight core yet because we still need a clean generated-data strategy for bank-local script bytes without dumping large ROM chunks into the project.

The older `PunchOutBank0Generated.c` `ptr3` command rows are still present as an experimental probe so the scaffold keeps running, but they are no longer considered the correct primary source for bank-0 boxer behavior.
