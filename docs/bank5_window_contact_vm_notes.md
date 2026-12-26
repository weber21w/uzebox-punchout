# Bank-5 Honda / Tyson window-contact VM, v36

v36 adds a provisional bank-specific gameplay-facing layer for opponent bank `$05`:

- Piston Honda 2 (`matchup $20`)
- Piston Honda 1 (`matchup $30`)
- Mike Tyson / Mr. Dream (`matchup $40`)

The lower scheduler path is ROM-derived:

```text
$B069 profile loader
-> $0500 scheduler rows
-> $B10A/$B139 selector
-> selected $B196 stream
-> $C4E7 frame-path trigger
-> bank-5 $C550 frame-command table
```

The new `PunchOutBank5WindowVM` then maps normalized `$90`/`$C550` frame-code state into provisional windows. `PunchOutBank5ContactVM` owns provisional damage and avoid overrides.

Current provisional policy:

```text
Honda:
$15/$16     -> jab/quick punch class
$17/$18     -> hook class
$19         -> uppercut/heavy, duckable
$1A/$1B     -> Honda rush/special, block-or-side-dodgeable

Tyson / Mr. Dream:
$15/$16     -> jab class
$17/$18     -> hook class
$19/$1A     -> uppercut/heavy, duckable
$1B-$1D     -> blitz/special, side-dodgeable
```

Damage is intentionally provisional:

```text
Honda 1 jab/hook/heavy/rush: 4 / 6 / 10 / 12
Honda 2 jab/hook/heavy/rush: 6 / 8 / 10 / 12
Tyson jab/hook/heavy/blitz: 8 / 12 / 14 / 18
```

This is not final parity. The exact next step is translating the bank-5 contact-byte/vulnerability routines so Honda rush and Tyson opening timing can replace these frame-code buckets.

See `docs/bank5_window_contact_vm_trace.csv` for the table emitted by `tools/trace_bank5_window_contact_vm.py`.

## v38 Mac-hit reward hook

This bank now has an `OnMacHit` hook called from `PunchOutCore.c` before `PunchOutRewardVM` applies damage and score. The hook is intentionally provisional, but it gives this bank a single replacement point for counter/special/star damage and score rules instead of relying on the generic body/head/counter/star values.
