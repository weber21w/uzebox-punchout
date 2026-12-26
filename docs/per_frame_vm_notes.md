# V9 per-frame opponent VM notes

V8 still treated `$B196` output as a coarse event scheduler: the Uzebox-side opponent layer waited for `opponent_action_timer` to expire, then asked the ROM-derived VM for the next event. That was useful for proving command families, but it was not close enough to the NES engine cadence.

V9 changes bank-0 opponents to run the selector/stream path every frame:

```text
frame tick
-> $B10A/$B139-style action-set selector check
-> decrement $39 as an 8-bit timer
-> only if the decrement reaches zero, dispatch $B196 commands
-> convert the new $90 frame code into the current provisional gameplay event
```

Important timing correction:

```text
$39 = 01 -> decrement to 00 -> dispatch command this frame
$39 = 00 -> decrement to FF -> no dispatch for 255 more frames
```

This means a script command that writes `$39 = 00` is a long wait, not an immediate repeat. V8 approximated this with a long event duration. V9 models the timer directly in `PO_PatternVM_Frame()`.

The live debug display now exposes the critical state bytes:

```text
$35 $36 $37 $39
$3A $90 $92 $3D
$0580-$0587
```

This is specifically meant to catch divergence around action-set locking/unlocking and selector requests.

Current limitation: V9 still maps `$90` frame codes into simplified gameplay buckets such as tell, attack, recover, and open. The timing cadence is better, but exact boxer parity still needs the routines that set `$36/$37/$0580-$058D` during Mac/opponent interactions.
